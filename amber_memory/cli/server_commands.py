"""The owner's server commands (M2), mixed into commands._Cli.

    token-new AGENT        a new token for an app; replaces its old one (console code)
    token-revoke AGENT     remove an app's token (console code)
    tokens                 read-only: which apps have a token (never the tokens)
    project-off PATH       no auto-recall in this folder and below (may run unattended)
    project-on PATH        auto-recall again there (console code)
    server-status          read-only: is the memory server running, is memory ready
    server-log [--lines N] read-only: the end of the server's log (states and counts,
                           never message or memory text)

A token is never printed. `token-new` writes it to the runtime folder's
client_tokens/<agent>.token, where the prompt hook reads it and the setup
script copies it into the AMBER_MEMORY_TOKEN environment variable.
"""

import json
import os
import socket
import urllib.request

from memory_system import ValidationError

from .. import settings, tokens
from .console import _safe


class ServerCommands:
    """Methods of _Cli; self.say and self.paths come from it."""

    def token_new(self, args) -> int:
        try:
            path = tokens.new_token(self.paths, args.agent_id)
        except ValidationError as exc:
            self.say(f"Not changed: {exc}")
            return 1
        self.say(f"New token for {_safe(args.agent_id)} written to {path}")
        self.say("(not shown here). Its old token, if any, no longer works. Restart the "
                 "app so it picks up the new one.")
        return 0

    def token_revoke(self, args) -> int:
        try:
            had = tokens.revoke(self.paths, args.agent_id)
        except ValidationError as exc:
            self.say(f"Not changed: {exc}")
            return 1
        self.say(f"Token of {_safe(args.agent_id)} removed." if had
                 else f"{_safe(args.agent_id)} had no token. Nothing changed.")
        return 0

    def tokens(self, args) -> int:
        names = tokens.agents(self.paths)
        self.say("Apps with a token: " + (", ".join(_safe(n) for n in names) or "none"))
        return 0

    def project_off(self, args) -> int:
        kept = settings.set_project_off(self.paths, args.path, True)
        self.say(f"Auto-recall is off in {_safe(args.path)} and below "
                 f"({len(kept)} folder(s) off in total).")
        return 0

    def project_on(self, args) -> int:
        kept = settings.set_project_off(self.paths, args.path, False)
        self.say(f"Auto-recall is on again in {_safe(args.path)} "
                 f"({len(kept)} folder(s) still off).")
        return 0

    def server_status(self, args) -> int:
        port = settings.server_port(self.paths)
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=1.0):
                pass
        except OSError:
            self.say(f"Memory server: not running (nothing listens on 127.0.0.1:{port}).")
            return 1
        state = "unknown (no app token to ask with)"
        for agent in tokens.agents(self.paths):
            try:
                with open(tokens.client_token_path(self.paths, agent), encoding="utf-8") as fh:
                    token = fh.read().strip()
                request = urllib.request.Request(
                    f"http://127.0.0.1:{port}/health",
                    headers={"Authorization": f"Bearer {token}"})
                opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
                with opener.open(request, timeout=2.0) as response:
                    state = json.loads(response.read().decode("utf-8")).get("memory", "?")
                break
            except Exception:
                continue
        self.say(f"Memory server: running on 127.0.0.1:{port}; memory {_safe(state)}.")
        return 0

    def server_log(self, args) -> int:
        path = os.path.join(self.paths.logs, "server.log")
        try:
            with open(path, encoding="utf-8", errors="replace") as fh:
                lines = fh.readlines()
        except OSError:
            self.say("No server log yet.")
            return 0
        for line in lines[-max(1, min(args.lines, 500)):]:
            self.say(_safe(line.rstrip("\n")))
        return 0
