"""Run the memory server:  python -m amber_memory.server

Listens on 127.0.0.1 only, at the port in settings (default 47330). Loads the
embedding model in the background at start; until it is ready, the hook adds
nothing and the tools say memory is loading. Logs go to the runtime folder's
logs/server.log and hold states and counts only, never message or memory text.

If the owner turned on remote access (settings.remote_access), a second listener,
also on 127.0.0.1, serves the narrower remote app (remote.py) for a tunnel. If it
cannot start (port taken), the local server keeps running and the log says so.

Started at Windows logon by scripts/install_autostart.ps1 (pythonw, no window).
Stop it before `upgrade` or `start-over`.
"""

import asyncio
import contextlib
import logging
import os
import sys


def main() -> int:
    import uvicorn

    from .. import settings
    from ..paths import resolve_paths
    from ..tokens import TokenBook
    from .app import build_app
    from .recall_service import RecallService
    from .remote import build_remote_app
    from .worker import KEEP_WARM_SEC, MemoryWorker
    from .write_service import WriteService
    from ..writer.reviewer import Reviewer

    paths = resolve_paths()
    os.makedirs(paths.logs, exist_ok=True)
    logging.basicConfig(filename=os.path.join(paths.logs, "server.log"),
                        level=logging.INFO, encoding="utf-8",
                        format="%(asctime)s %(levelname)s %(message)s")
    log = logging.getLogger("amber_memory.server")
    port = settings.server_port(paths)
    # Always-on: keep the database open and the model warm (worker.py explains why).
    worker = MemoryWorker(paths, idle_close=None, keep_warm=KEEP_WARM_SEC, say=log.info)
    service = RecallService(worker, say=log.info)
    reviewer = Reviewer(worker, say=log.info)
    writes = WriteService(worker, service.sessions)      # one holding area for both apps
    book = TokenBook(paths)
    local = uvicorn.Server(_config(build_app(service, book, port, writes, reviewer), port))
    extras = []
    remote = settings.remote_access(paths)
    if remote:
        app = build_remote_app(service, book, remote, writes)
        extras.append(_extra_server(_config(app, remote["port"])))
        log.info("remote access on: 127.0.0.1:%s for %d agent(s)",
                 remote["port"], len(remote["agents"]))
    worker.start()
    log.info("starting on 127.0.0.1:%s (home %s)", port, paths.home)
    try:
        asyncio.run(_serve(local, extras, log))
    finally:
        reviewer.stop()
        worker.stop()
        log.info("stopped")
    return 0


def _config(app, port):
    import uvicorn
    # access_log off: request lines would be noise; bodies are never logged.
    return uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning",
                          access_log=False, log_config=None)


def _extra_server(config):
    """A uvicorn server that leaves Ctrl+C / signals to the local server, which
    then stops it (two servers in one loop would otherwise fight over them)."""
    import uvicorn

    class ExtraServer(uvicorn.Server):
        @contextlib.contextmanager
        def capture_signals(self):
            yield
    return ExtraServer(config)


async def _serve(local, extras, log):
    """Run the local server; extra listeners live and die with it, never the reverse."""
    async def guarded(server):
        try:
            await server.serve()
        except SystemExit:                 # uvicorn exits like this when it cannot bind
            log.warning("remote listener on port %s could not start", server.config.port)

    tasks = [asyncio.create_task(guarded(s)) for s in extras]
    try:
        await local.serve()
    finally:
        for server in extras:
            server.should_exit = True
        await asyncio.gather(*tasks, return_exceptions=True)


if __name__ == "__main__":
    sys.exit(main())
