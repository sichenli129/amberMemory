"""Run the memory server:  python -m amber_memory.server

Listens on 127.0.0.1 only, at the port in settings (default 47330). Loads the
embedding model in the background at start; until it is ready, the hook adds
nothing and the tools say memory is loading. Logs go to the runtime folder's
logs/server.log and hold states and counts only, never message or memory text.

Started at Windows logon by scripts/install_autostart.ps1 (pythonw, no window).
Stop it before `upgrade` or `start-over`.
"""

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
    from .worker import KEEP_WARM_SEC, MemoryWorker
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
    app = build_app(service, TokenBook(paths), port, reviewer=reviewer)
    worker.start()
    log.info("starting on 127.0.0.1:%s (home %s)", port, paths.home)
    try:
        # access_log off: request lines would be noise; bodies are never logged.
        uvicorn.run(app, host="127.0.0.1", port=port, log_level="warning",
                    access_log=False, log_config=None)
    finally:
        reviewer.stop()
        worker.stop()
        log.info("stopped")
    return 0


if __name__ == "__main__":
    sys.exit(main())
