"""Claude Desktop's link to the memory server: MCP over stdio <-> the server's /mcp.

Claude Desktop's chat starts local MCP servers as programs that talk JSON-RPC
over stdin/stdout (claude_desktop_config.json, "command" + "args"); it cannot
send a header to a local HTTP server itself. This program is that program:

    python -I -S scripts/desktop_bridge.py claude-desktop

Each line on stdin is one JSON-RPC message. It is posted to
http://127.0.0.1:<port>/mcp with the app's token; the server's JSON answer is
written back as one line on stdout. Notifications get no answer. When the
server cannot be reached, a request gets a JSON-RPC error that says so, so the
chat shows a plain reason instead of hanging.

Standard library only and no import of amber_memory (like hook_client.py). The
runtime folder, port and token file follow the same rules as hook_client.py:
AMBER_MEMORY_HOME, else C:\\amberData on Windows / ~/.amber_memory elsewhere;
the token from client_tokens/<app-id>.token, never from an argument. Nothing is
logged; message text never leaves this PC.
"""

import http.client
import json
import os
import sys
import threading

DEFAULT_PORT = 47330
TIMEOUT_SEC = 60            # recall can wait for the model to load
DOWN = ("The amber memory server is not reachable on this PC. Start it (it starts "
        "at logon), then try again.")


def home() -> str:
    env = os.environ.get("AMBER_MEMORY_HOME")
    if env:
        return env
    return "C:\\amberData" if os.name == "nt" else os.path.join(
        os.path.expanduser("~"), ".amber_memory")


def port(folder: str) -> int:
    try:
        with open(os.path.join(folder, "settings.json"), encoding="utf-8") as fh:
            value = json.load(fh).get("server_port")
        if isinstance(value, int) and not isinstance(value, bool) and 1024 <= value <= 65535:
            return value
    except (OSError, ValueError, AttributeError):
        pass
    return DEFAULT_PORT


def read_token(folder: str, agent: str) -> str:
    if not agent.replace("-", "").replace("_", "").replace(".", "").isalnum():
        return ""
    try:
        with open(os.path.join(folder, "client_tokens", agent + ".token"), encoding="utf-8") as fh:
            return fh.read().strip()
    except OSError:
        return ""


def from_sse(text: str) -> list:
    """The JSON messages in a text/event-stream body (the server answers plain
    JSON today; this keeps the bridge working if that changes)."""
    found = []
    for line in text.splitlines():
        if line.startswith("data:"):
            try:
                found.append(json.loads(line[5:].strip()))
            except ValueError:
                pass
    return found


class Bridge:
    def __init__(self, port_number: int, token: str, out=None):
        self.port = port_number
        self.token = token
        self.out = out or sys.stdout
        self.lock = threading.Lock()

    def send(self, message) -> None:
        line = json.dumps(message, ensure_ascii=False, separators=(",", ":"))
        with self.lock:
            self.out.write(line + "\n")
            self.out.flush()

    def post(self, body: bytes) -> list:
        """POST one message; the JSON-RPC messages the server answered."""
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=TIMEOUT_SEC)
        try:
            conn.request("POST", "/mcp", body=body, headers={
                "Host": f"127.0.0.1:{self.port}",
                "Authorization": f"Bearer {self.token}",
                "Content-Type": "application/json",
                "Accept": "application/json, text/event-stream"})
            reply = conn.getresponse()
            data = reply.read().decode("utf-8", "replace")
            kind = reply.getheader("Content-Type", "")
        finally:
            conn.close()
        if reply.status == 401:
            raise PermissionError("The amber memory server refused this app's token. "
                                  "Run scripts/setup_claude_desktop.py again.")
        if reply.status >= 400:
            raise OSError(f"server answered {reply.status}")
        if reply.status in (202, 204) or not data.strip():
            return []
        if "text/event-stream" in kind:
            return from_sse(data)
        answer = json.loads(data)
        return answer if isinstance(answer, list) else [answer]

    def handle(self, line: str) -> None:
        try:
            message = json.loads(line)
        except ValueError:
            self.send({"jsonrpc": "2.0", "id": None,
                       "error": {"code": -32700, "message": "Parse error"}})
            return
        ident = message.get("id") if isinstance(message, dict) else None
        try:
            for answer in self.post(line.encode("utf-8")):
                self.send(answer)
        except Exception as exc:                  # server down, refused, garbled
            if ident is not None:
                reason = str(exc) if isinstance(exc, PermissionError) else DOWN
                self.send({"jsonrpc": "2.0", "id": ident,
                           "error": {"code": -32603, "message": reason}})

    def run(self, lines) -> None:
        """One thread per message, so a slow recall never holds up a ping."""
        workers = []
        for line in lines:
            if line.strip():
                worker = threading.Thread(target=self.handle, args=(line.strip(),), daemon=True)
                worker.start()
                workers.append(worker)
                workers = [w for w in workers if w.is_alive()]
        for worker in workers:
            worker.join(TIMEOUT_SEC + 5)


def main(argv) -> int:
    agent = argv[1] if len(argv) > 1 else "claude-desktop"
    folder = home()
    token = read_token(folder, agent)
    if not token:
        sys.stderr.write(f"amber memory: no token for '{agent}'. Run "
                         "scripts/setup_claude_desktop.py first.\n")
        return 1
    stdin = open(sys.stdin.fileno(), encoding="utf-8", closefd=False)
    stdout = open(sys.stdout.fileno(), "w", encoding="utf-8", newline="\n", closefd=False)
    Bridge(port(folder), token, stdout).run(stdin)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
