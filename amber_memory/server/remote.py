"""The remote surface for cloud connectors (Claude's custom connectors): MCP only.

Off unless the owner turned on ``remote_access`` in settings (settings.py). Then
the server opens a second listener, still bound to 127.0.0.1, at its own port, for
a tunnel (for example cloudflared) to forward to. That listener is narrower than
the local one by construction, so a tunnel misconfiguration cannot widen it:

- only ``POST/GET /mcp``: no prompt hook, no session-end hook, no /health
  (a remote app must not hand the server "the owner's typing", and the hooks
  would let it);
- only ``Host: <public_host>`` (DNS-rebinding protection, and a request that
  did not come through the tunnel's public name is refused);
- only the tokens of the agents listed in ``remote_access.agents``. A local
  app's token (claude-code, claude-desktop) is refused here even if it leaks.

The tools are the same as the local ones (tools.py), so a remote app has agent
rights only: reads, and writes that wait in the owner's inbox as ``unverified``
(it has no prompt hook). Owner powers are never reachable, as in app.py.
"""

from ..tokens import TokenBook
from .app import Guard, new_mcp
from .recall_service import RecallService
from .tools import add_read_tools, add_write_tools, caller
from .write_service import WriteService

MCP_PATH = "/mcp"


def remote_hosts(public_host: str) -> set:
    return {public_host, f"{public_host}:443"}


def build_remote_app(service: RecallService, tokens: TokenBook, remote: dict,
                     writes: WriteService = None):
    """The ASGI app for ``remote`` (``settings.remote_access``'s answer)."""
    writes = writes or WriteService(service.worker, service.sessions)
    hosts = remote_hosts(remote["host"])
    agents = frozenset(remote["agents"])
    mcp = new_mcp(remote["port"], hosts, [f"https://{remote['host']}"])
    agent_of = _only(caller(tokens), agents)
    add_read_tools(mcp, service, agent_of)
    add_write_tools(mcp, writes, agent_of)
    return Guard(mcp.streamable_http_app(), tokens, hosts, agents=agents,
                 routes={MCP_PATH})


def _only(agent_of, agents: frozenset):
    """Second check inside each tool call: the Guard already refused others."""
    def checked(ctx):
        agent = agent_of(ctx)
        if agent not in agents:
            raise PermissionError("unknown caller")
        return agent
    return checked
