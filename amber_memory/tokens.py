"""App tokens: which app (agent id) is calling the memory server.

Each app that talks to the server (Claude Code first) gets one random token.
The server never trusts an LLM's claim about who it is: it maps the token in
the request's ``Authorization: Bearer`` header to an agent id.

- ``tokens.json`` (runtime folder) stores only SHA-256 hashes of the tokens,
  so the file alone cannot be used to call the server.
- ``client_tokens/<agent>.token`` holds the plain token for the app's own
  setup (the prompt hook reads it; the setup script copies it into the
  ``AMBER_MEMORY_TOKEN`` environment variable for Claude Code's MCP config).
  It is never printed.

Honest limit (design section 3): a token is readable by programs the owner
runs, including an agent's shell. It only ever grants agent rights, the same
as the agent's own tools; owner powers are never reachable through the server.
"""

import hashlib
import hmac
import json
import os
import secrets
from typing import Optional

from .identity import agent_actor
from .paths import MemoryPaths


def _digest(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _read(paths: MemoryPaths) -> dict:
    try:
        with open(paths.tokens, encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, ValueError):
        return {}
    table = data.get("tokens") if isinstance(data, dict) else None
    return {k: v for k, v in table.items() if isinstance(k, str) and isinstance(v, str)} \
        if isinstance(table, dict) else {}


def _write(paths: MemoryPaths, table: dict) -> None:
    os.makedirs(paths.home, exist_ok=True)
    tmp = paths.tokens + ".tmp"
    with open(tmp, "w", encoding="utf-8", newline="\n") as fh:
        json.dump({"tokens": table}, fh, indent=2)
        fh.write("\n")
    os.replace(tmp, paths.tokens)


def client_token_path(paths: MemoryPaths, agent_id: str) -> str:
    agent_actor(agent_id)                      # validates the id (a short slug)
    return os.path.join(paths.client_tokens, agent_id + ".token")


def new_token(paths: MemoryPaths, agent_id: str) -> str:
    """Create a fresh token for ``agent_id``, replacing its old one.

    Stores the hash and writes the plain token to client_tokens/<agent>.token.
    Returns the path of that file (never the token itself).
    """
    path = client_token_path(paths, agent_id)
    token = secrets.token_urlsafe(32)
    table = {h: a for h, a in _read(paths).items() if a != agent_id}
    table[_digest(token)] = agent_id
    os.makedirs(paths.client_tokens, exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(token + "\n")
    os.replace(tmp, path)
    _write(paths, table)
    return path


def revoke(paths: MemoryPaths, agent_id: str) -> bool:
    """Remove ``agent_id``'s token. True if it had one."""
    table = _read(paths)
    kept = {h: a for h, a in table.items() if a != agent_id}
    _write(paths, kept)
    try:
        os.remove(client_token_path(paths, agent_id))
    except OSError:
        pass
    return len(kept) != len(table)


def agents(paths: MemoryPaths) -> list:
    """The agent ids that have a token (no secrets)."""
    return sorted(set(_read(paths).values()))


class TokenBook:
    """The server's view: header value -> agent id, re-reading the file when it changes."""

    def __init__(self, paths: MemoryPaths):
        self._paths = paths
        self._stamp = None
        self._table = {}

    def _refresh(self) -> None:
        try:
            stamp = os.stat(self._paths.tokens).st_mtime_ns
        except OSError:
            stamp = None
        if stamp != self._stamp:
            self._table = _read(self._paths)
            self._stamp = stamp

    def agent_for(self, authorization: Optional[str]) -> Optional[str]:
        if not isinstance(authorization, str) or not authorization.startswith("Bearer "):
            return None
        token = authorization[len("Bearer "):].strip()
        if not token:
            return None
        self._refresh()
        digest = _digest(token)
        for known, agent_id in self._table.items():
            if hmac.compare_digest(known, digest):
                return agent_id
        return None
