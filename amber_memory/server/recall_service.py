"""What the server does with a message and with the read tools.

Pure logic between the HTTP layer (app.py) and the worker: no web framework
here, so it is tested directly.

prompt(agent, payload) — the Claude Code prompt hook (design section 5):
  1. remember the owner's message as this session's "previous message";
  2. obey the switches: main switch + health (else nothing), ``auto_recall``
     (off / shadow / on), the per-project off list;
  3. the rule Router looks at the CURRENT message only (small talk stays small
     talk); if it searches, the search text is the previous message plus the
     current one, so follow-ups carry their topic;
  4. drop memories already added in this session;
  5. log ids only; ``on`` returns the guarded text as the hook's context.
  Any failure, or more than DEADLINE_SEC, means "nothing added".

tool_recall / tool_timeline — the MCP read tools. They ignore ``auto_recall``
(that switch is about the automatic hook) but obey the main switch and health.
"""

import os
import re
import time
from concurrent.futures import TimeoutError as FutureTimeout
from datetime import datetime, timedelta

from memory_system import recall, schema
from memory_system.retrieval.render import block, render_line
from memory_system.retrieval.router import route as rule_route

from .. import recall_log, settings
from ..guard import GUARD_NOTE
from ..identity import agent_actor
from ..owner_time import owner_now
from .sessions import SessionBook
from . import prompt_router
from .worker import MemoryWorker, Unavailable

DEADLINE_SEC = 2.0
TOOL_DEADLINE_SEC = 10.0
# Long prompts (pasted code, logs): the embedder sees the start and the end.
HEAD_CHARS, TAIL_CHARS = 1000, 1000
MAX_PROMPT_CHARS = 200_000
_DAY = re.compile(r"\d{4}-\d{2}-\d{2}")


def search_text(message: str) -> str:
    if len(message) <= HEAD_CHARS + TAIL_CHARS:
        return message
    return message[:HEAD_CHARS] + "\n…\n" + message[-TAIL_CHARS:]


class RecallService:
    def __init__(self, worker: MemoryWorker, sessions: SessionBook = None, *,
                 deadline: float = DEADLINE_SEC, say=print):
        self.worker = worker
        self.paths = worker.paths
        self.sessions = sessions or SessionBook()
        self._deadline, self._say = deadline, say

    # -- the prompt hook ------------------------------------------------------------

    def prompt(self, agent_id: str, payload) -> dict:
        """The hook's JSON answer: {} (nothing added) or context + a short line."""
        started = time.perf_counter()
        try:
            return self._prompt(agent_id, payload, started)
        except Exception as exc:                # the prompt must never be affected
            self._say(f"[amber memory] hook skipped ({type(exc).__name__})")
            return {}

    def _prompt(self, agent_id, payload, started):
        fields = _prompt_fields(payload)
        if fields is None or not settings.integration_allowed(self.paths):
            return {}
        message, session_id, cwd = fields
        previous = self.sessions.previous(session_id)
        self.sessions.record_message(session_id, message, agent=agent_id)
        mode = settings.auto_recall_mode(self.paths)
        if mode == "off":
            return {}
        entry = {"at": owner_now(self.paths).isoformat(timespec="seconds"),
                 "agent": agent_id, "mode": mode,
                 "project": os.path.basename(str(cwd).rstrip("\\/")) if cwd else ""}
        if settings.project_is_off(self.paths, cwd):
            return self._finish(entry, started, "skipped:project_off")
        if agent_id == "codex" and not os.path.exists(
                os.path.join(self.paths.home, "legacy-codex-recall.flag")):
            message, previous, kind = prompt_router.plan(message, previous)
            if kind != "search" or not message.strip():
                entry.update(route=kind, tokens=0, memories=[])
                self._finish(entry, started, "nothing")
                if kind == "recent" and mode == "on":
                    count = self.sessions.last_count(session_id, agent_id)
                    if count is not None:
                        return {"hookSpecificOutput": {
                            "hookEventName": "UserPromptSubmit",
                            "additionalContext": (
                                f"Last nonempty automatic recall in this session returned {count} "
                                "notes. Refer to the earlier recall block for their contents.")}}
                return {}
        already = self.sessions.given(session_id)
        query = search_text(message)
        if previous:
            query = search_text(previous) + "\n" + query
        future = self.worker.submit(self._recall_job(agent_id, message, query))
        try:
            result = future.result(timeout=self._deadline)
        except FutureTimeout:
            future.cancel()
            return self._finish(entry, started, "skipped:timeout")
        except Unavailable as exc:
            return self._finish(entry, started, "skipped:unavailable", detail=str(exc))
        return self._answer(entry, started, result, already, mode, session_id)

    def _recall_job(self, agent_id, message, query):
        """The worker job: recall for this agent, routed by the current message."""
        def job(store, ready):
            view = store.agent_view(agent_actor(agent_id))
            current = message
            result = recall(view, query, now=owner_now(self.paths),
                            min_score=ready.min_score,
                            router=lambda _text, now: rule_route(current, now))
            return result
        return job

    def _answer(self, entry, started, result, already, mode, session_id):
        """Log the outcome; in `on` mode, give the new memories to the agent."""
        entry["route"] = result.route.reason
        if result.degraded:                     # no similarity gate: never add noise
            return self._finish(entry, started, f"skipped:{result.degraded}")
        fresh = [m for m in result.memories if m.memory.record.id not in already]
        entry["memories"] = [{"id": m.memory.record.id, "why": m.why,
                              "score": None if m.score is None else round(m.score, 3),
                              "tokens": m.tokens} for m in fresh]
        entry["tokens"] = sum(m.tokens for m in fresh)
        if result.memories and not fresh:
            return self._finish(entry, started, "nothing:all_given")
        if not fresh:
            return self._finish(entry, started, "nothing")
        if mode == "shadow":
            return self._finish(entry, started, "shadow")
        self.sessions.record_given(session_id, [m.memory.record.id for m in fresh],
                                   agent=entry["agent"])
        self._finish(entry, started, "injected")
        text = GUARD_NOTE + block(m.line for m in fresh)
        return {"hookSpecificOutput": {"hookEventName": "UserPromptSubmit",
                                       "additionalContext": text},
                "systemMessage": f"🧠 amber memory: {len(fresh)} "
                                 f"memor{'y' if len(fresh) == 1 else 'ies'} recalled"}

    def _finish(self, entry, started, outcome, detail=""):
        entry["outcome"] = outcome
        entry["ms"] = int((time.perf_counter() - started) * 1000)
        if detail:
            entry["detail"] = detail
        try:
            recall_log.append(self.paths, entry)
        except OSError:
            pass
        return {}

    # -- the read tools ---------------------------------------------------------------

    def _run_tool(self, job):
        if not settings.integration_allowed(self.paths):
            return "amber memory is switched off or not healthy; nothing was searched."
        future = self.worker.submit(job)
        try:
            return future.result(timeout=TOOL_DEADLINE_SEC)
        except FutureTimeout:
            future.cancel()
            return "amber memory did not answer in time; nothing was searched."
        except Unavailable as exc:
            return f"amber memory is unavailable right now ({exc}); nothing was searched."

    def tool_recall(self, agent_id: str, query: str) -> str:
        if not isinstance(query, str) or not query.strip():
            return "Give a question or topic to search for."
        text = search_text(query)

        def job(store, ready):
            view = store.agent_view(agent_actor(agent_id))
            result = recall(view, text, now=owner_now(self.paths), min_score=ready.min_score)
            if result.degraded:
                return "Meaning search failed this time; nothing reliable was found."
            if not result.memories:
                return "No stored memory is relevant to this."
            # Tools show each memory's id, so update_fact / forget / show_evidence
            # can name it; the automatic hook leaves ids out to save tokens.
            return GUARD_NOTE + block(f"{m.line}  [id {m.memory.record.id}]"
                                      for m in result.memories)
        return self._run_tool(job)

    def tool_timeline(self, agent_id: str, after: str, before: str) -> str:
        if not (isinstance(after, str) and _DAY.fullmatch(after)
                and isinstance(before, str) and _DAY.fullmatch(before)):
            return "Give both days as YYYY-MM-DD (after is included, before is not)."
        try:
            now = owner_now(self.paths)
            start = datetime.fromisoformat(after).replace(tzinfo=now.tzinfo)
            end = datetime.fromisoformat(before).replace(tzinfo=now.tzinfo)
        except ValueError:
            return "Those are not real calendar days."
        if end <= start or end - start > timedelta(days=3700):
            return "The period must be at least one day and at most about ten years."

        def job(store, ready):
            view = store.agent_view(agent_actor(agent_id))
            events = view.list_memories(
                limit=200, event_after=schema.format_timestamp(start),
                event_before=schema.format_timestamp(end - timedelta(seconds=1)))
            if not events:
                return f"No dated events stored between {after} and {before}."
            events = sorted(events, key=lambda m: m.record.event_at)[-50:]
            return GUARD_NOTE + block(f"{render_line(m, now.tzinfo)}  [id {m.record.id}]"
                                      for m in events)
        return self._run_tool(job)


def _prompt_fields(payload):
    """(message, session_id, cwd) from a prompt hook body, or None if unusable."""
    if not isinstance(payload, dict):
        return None
    message = payload.get("prompt")
    session_id = payload.get("session_id")
    if not isinstance(message, str) or not message.strip() \
            or not isinstance(session_id, str) or not session_id \
            or len(message) > MAX_PROMPT_CHARS:
        return None
    return message, session_id, payload.get("cwd")
