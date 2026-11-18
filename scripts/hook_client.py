"""Claude Code's prompt hook: forward the typed message to the memory server.

Configured as a `command` hook on the UserPromptSubmit event (all projects):

    python C:\\amberMemory\\scripts\\hook_client.py claude-code

Claude Code sends the event as JSON on stdin (prompt, session_id, cwd, ...).
This script posts it to http://127.0.0.1:<port>/hook/prompt with the app's
token and prints the server's answer (hookSpecificOutput.additionalContext +
systemMessage) to stdout, which Claude Code adds to the message.

It must NEVER block or break a prompt. Claude Code's docs: only exit code 2
blocks; any other failure lets the prompt through. So every error path here
prints nothing and exits 0, and the request gives up after TIMEOUT_SEC.

Standard library only and no import of amber_memory, so it starts fast. The
runtime folder and port follow the same rules as amber_memory.paths/settings:
AMBER_MEMORY_HOME, else C:\\amberData on Windows / ~/.amber_memory elsewhere;
the port from settings.json ("server_port"), else 47330.
"""

import json
import os
import sys
import urllib.request

TIMEOUT_SEC = 2.5
DEFAULT_PORT = 47330


def _home() -> str:
    env = os.environ.get("AMBER_MEMORY_HOME")
    if env:
        return env
    return "C:\\amberData" if os.name == "nt" else os.path.join(
        os.path.expanduser("~"), ".amber_memory")


def _port(home: str) -> int:
    try:
        with open(os.path.join(home, "settings.json"), encoding="utf-8") as fh:
            value = json.load(fh).get("server_port")
        if isinstance(value, int) and not isinstance(value, bool) and 1024 <= value <= 65535:
            return value
    except (OSError, ValueError, AttributeError):
        pass
    return DEFAULT_PORT


def main(argv) -> int:
    agent = argv[1] if len(argv) > 1 else "claude-code"
    if not agent.replace("-", "").replace("_", "").replace(".", "").isalnum():
        return 0
    home = _home()
    try:
        with open(os.path.join(home, "client_tokens", agent + ".token"), encoding="utf-8") as fh:
            token = fh.read().strip()
        body = sys.stdin.buffer.read()
        if not token or not body:
            return 0
        request = urllib.request.Request(
            f"http://127.0.0.1:{_port(home)}/hook/prompt", data=body, method="POST",
            headers={"Authorization": f"Bearer {token}",
                     "Content-Type": "application/json"})
        # No proxies: the server is on this PC.
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open(request, timeout=TIMEOUT_SEC) as response:
            answer = json.loads(response.read().decode("utf-8"))
        if isinstance(answer, dict) and answer:
            sys.stdout.buffer.write(json.dumps(answer, ensure_ascii=False).encode("utf-8"))
    except Exception:
        pass                                   # never affect the prompt
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
