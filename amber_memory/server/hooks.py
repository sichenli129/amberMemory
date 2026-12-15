"""The plain HTTP routes beside MCP: Claude Code's prompt and session-end hooks,
and /health. Bodies over MAX_BODY_BYTES or not JSON are ignored (empty answer)."""

import json
import re
import sqlite3

from ..work import Work, session_key
from .. import settings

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
        hint = await anyio.to_thread.run_sync(_work_hint, service, agent, payload, "prompt")
        if hint:
            output = answer.setdefault("hookSpecificOutput", {"hookEventName": "UserPromptSubmit"})
            output["additionalContext"] = (output.get("additionalContext", "") + "\n" + hint).strip()
        return JSONResponse(answer)

    @mcp.custom_route("/hook/work", methods=["POST"])
    async def hook_work(request: Request):
        agent, body = await read_json(request)
        if isinstance(body, dict):
            event = body.get("hook_event_name")
            if event == "PostToolUse":
                await anyio.to_thread.run_sync(_work_hint, service, agent, body, "edit")
            if event == "Stop" and not body.get("stop_hook_active"):
                hint = await anyio.to_thread.run_sync(_work_hint, service, agent, body, "stop")
                if hint:
                    return JSONResponse({"decision": "block", "reason": hint})
        return JSONResponse({})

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


def _work_hint(service, agent, payload, event):
    if not isinstance(payload, dict):
        return ""
    sid = payload.get("session_id")
    if not isinstance(sid, str) or not sid:
        return ""
    try:
        if not settings.integration_allowed(service.paths):
            return ""
        hint = Work(service.paths).event(agent, sid, event)
        if event == "prompt" and not hint and re.search(
                "project|项目|amber|交接|继续开发|继续设计", str(payload.get("prompt", "")), re.I):
            return f"[Work session {session_key(agent, sid)} for requested project_create/resume only]"
        return hint
    except (OSError, sqlite3.Error):
        return ""
