"""The plain HTTP routes beside MCP: Claude Code's prompt and session-end hooks,
and /health. Bodies over MAX_BODY_BYTES or not JSON are ignored (empty answer)."""

import json

import anyio
from mcp.server.fastmcp import FastMCP
from starlette.requests import Request
from starlette.responses import JSONResponse

from ..tokens import TokenBook
from ..writer.reviewer import Reviewer
from .recall_service import RecallService

MAX_BODY_BYTES = 1_000_000


def add_hook_routes(mcp: FastMCP, service: RecallService, tokens: TokenBook,
                    reviewer: Reviewer = None) -> None:
    async def read_json(request: Request):
        agent = tokens.agent_for(request.headers.get("authorization"))
        body = await request.body()
        if agent is None or len(body) > MAX_BODY_BYTES:
            return agent, None
        try:
            return agent, json.loads(body.decode("utf-8"))
        except (UnicodeDecodeError, ValueError):
            return agent, None

    @mcp.custom_route("/hook/prompt", methods=["POST"])
    async def hook_prompt(request: Request):
        agent, payload = await read_json(request)
        if payload is None:
            return JSONResponse({})
        answer = await anyio.to_thread.run_sync(service.prompt, agent, payload)
        return JSONResponse(answer)

    @mcp.custom_route("/hook/session-end", methods=["POST"])
    async def hook_session_end(request: Request):
        agent, payload = await read_json(request)
        if payload is not None and reviewer is not None:
            reviewer.enqueue(payload)              # returns at once; never blocks
        return JSONResponse({})

    @mcp.custom_route("/health", methods=["GET"])
    async def health(request: Request):
        state, _detail = service.worker.status()
        return JSONResponse({"ok": True, "memory": state})
