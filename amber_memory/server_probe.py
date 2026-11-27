"""Is the memory server running? Used by the console (`server-status`) and the
Control UI. Standard library only; it never imports the server package."""

import json
import socket
import urllib.request

from . import settings, tokens


def probe(paths) -> tuple:
    """(running, memory state or None). The state comes from /health, asked
    with any app token the owner made; None when no token can ask."""
    port = settings.server_port(paths)
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=1.0):
            pass
    except OSError:
        return False, None
    for agent in tokens.agents(paths):
        try:
            with open(tokens.client_token_path(paths, agent), encoding="utf-8") as fh:
                token = fh.read().strip()
            request = urllib.request.Request(f"http://127.0.0.1:{port}/health",
                                             headers={"Authorization": f"Bearer {token}"})
            opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
            with opener.open(request, timeout=2.0) as response:
                return True, json.loads(response.read().decode("utf-8")).get("memory", "?")
        except Exception:
            continue
    return True, None
