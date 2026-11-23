"""Claude Code's prompt hook: forward the typed message to the memory server.

Configured as `command` hooks (all projects):

    UserPromptSubmit:  python -I -S scripts/hook_client.py claude-code
    SessionEnd:        python -I -S scripts/hook_client.py claude-code session-end
                       (tells the server a session ended; prints nothing)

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
import socket
import sys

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


def _post(port: int, token: str, body: bytes, endpoint: str = "/hook/prompt") -> bytes:
    """One HTTP/1.1 POST to the local server over a plain socket.

    Deliberately not urllib: importing it (http.client, email, ssl, ...) costs
    a few hundred milliseconds on every message. The server is on this PC, so
    no proxy, TLS or redirect handling is needed. Raises on anything unexpected.
    """
    head = (f"POST {endpoint} HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\n"
            f"Authorization: Bearer {token}\r\nContent-Type: application/json\r\n"
            f"Content-Length: {len(body)}\r\nConnection: close\r\n\r\n").encode("ascii")
    with socket.create_connection(("127.0.0.1", port), timeout=TIMEOUT_SEC) as sock:
        sock.settimeout(TIMEOUT_SEC)
        sock.sendall(head + body)
        chunks = []
        while True:
            chunk = sock.recv(65536)
            if not chunk:
                break
            chunks.append(chunk)
    raw = b"".join(chunks)
    header, _, payload = raw.partition(b"\r\n\r\n")
    status = header.split(b"\r\n", 1)[0].split()
    if len(status) < 2 or status[1] != b"200":
        raise OSError("server refused")
    if b"transfer-encoding: chunked" in header.lower():
        payload = _unchunk(payload)
    return payload


def _unchunk(data: bytes) -> bytes:
    out = []
    while data:
        size_line, _, rest = data.partition(b"\r\n")
        size = int(size_line.split(b";")[0], 16)
        if size == 0:
            break
        out.append(rest[:size])
        data = rest[size + 2:]
    return b"".join(out)


ENDPOINTS = {"prompt": "/hook/prompt", "session-end": "/hook/session-end"}


def main(argv) -> int:
    if os.environ.get("AMBER_MEMORY_HOOK_OFF"):
        return 0                    # the reviewer's own `claude -p` run: stay silent
    agent = argv[1] if len(argv) > 1 else "claude-code"
    endpoint = ENDPOINTS.get(argv[2] if len(argv) > 2 else "prompt")
    if endpoint is None:
        return 0
    if not agent.replace("-", "").replace("_", "").replace(".", "").isalnum():
        return 0
    home = _home()
    try:
        with open(os.path.join(home, "client_tokens", agent + ".token"), encoding="utf-8") as fh:
            token = fh.read().strip()
        body = sys.stdin.buffer.read()
        if not token or not body:
            return 0
        answer = json.loads(_post(_port(home), token, body, endpoint).decode("utf-8"))
        if endpoint == ENDPOINTS["prompt"] and isinstance(answer, dict) and answer:
            sys.stdout.buffer.write(json.dumps(answer, ensure_ascii=False).encode("utf-8"))
    except Exception:
        pass                                   # never affect the prompt
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
