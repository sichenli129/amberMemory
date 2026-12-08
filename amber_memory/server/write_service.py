"""The write tools' logic: remember, update_fact, forget, my_requests, show_evidence.

Order of checks for remember / update_fact (design 7.2; every step is code):

1. clean the text; a secret-shaped text is refused and nothing is kept;
2. the quote must be the owner's own words from a recent message that this
   app's prompt hook delivered (sessions.py); otherwise refused ("no
   evidence"). An app that has no prompt hook (nothing delivered lately, such
   as Claude Desktop chat) cannot prove the quote, so its write always goes to
   the owner's inbox marked "unverified", with its quote as the evidence to
   check; it is never written directly;
3. on the worker: a named ``replaces`` must be a memory this agent can see;
   the closest stored memories are compared (rules.closest): the same fact
   already stored -> nothing written; a similar one with nothing named to
   replace -> inbox;
4. written directly only when the quoted message explicitly asks to remember
   (rules.asks_to_remember); otherwise -> the owner's inbox;
5. a direct write: the server (actor "system", never the agent) stores the
   quoted owner message as the evidence source, masked by the never-store
   check; the agent's actor creates or supersedes the memory; the new memory
   is embedded at once.

forget only files a deletion request; the answer says plainly that nothing was
deleted. Every answer is plain text meant for the agent to relay honestly.
"""

import uuid
from concurrent.futures import TimeoutError as FutureTimeout
from datetime import datetime, timezone

from memory_system import ActorContext, MemorySystemError, NotFoundError, schema
from memory_system.retrieval.render import block, one_line

from .. import settings
from ..guard import GUARD_NOTE
from ..identity import agent_actor
from ..writer import never_store, rules
from ..writer.inbox import Inbox, InboxFull
from .sessions import MIN_QUOTE_CHARS, HeldMessage, SessionBook, normalize
from .worker import MemoryWorker, Unavailable

SERVER_ACTOR = ActorContext("system", "amber-server")
TOOL_DEADLINE_SEC = 20.0
MAX_PENDING_REQUESTS = 20
INBOX_HINT = ("They review it on their own computer (`python -m amber_memory inbox`). "
              "Tell them it is waiting for their approval, not that it was saved.")
_WHY = {"not_explicit": "the user did not explicitly ask to remember it",
        "similar": "it may be a change to, or a rewording of, an existing memory",
        "replaces": "it would replace an existing memory",
        "unverified": ("this app cannot show the server the user's own typing, so the "
                       "user checks the quote")}


def _cmd() -> str:
    return str(uuid.uuid4())


class WriteService:
    def __init__(self, worker: MemoryWorker, sessions: SessionBook, inbox: Inbox = None):
        self.worker, self.sessions = worker, sessions
        self.paths = worker.paths
        self.inbox = inbox or Inbox(self.paths)

    def _run(self, job) -> str:
        if not settings.integration_allowed(self.paths):
            return "NOT done: amber memory is switched off or not healthy."
        future = self.worker.submit(job)
        try:
            return future.result(timeout=TOOL_DEADLINE_SEC)
        except FutureTimeout:
            future.cancel()
            return "NOT done: amber memory did not answer in time."
        except Unavailable as exc:
            return f"NOT done: amber memory is unavailable right now ({exc})."
        except NotFoundError:
            return "NOT done: no such memory is visible to you."
        except MemorySystemError as exc:
            return f"NOT done: the memory store refused ({type(exc).__name__})."

    def _propose(self, agent, text, held, reason, *, event_date=None, replaces=None,
                 similar=None) -> str:
        try:
            pid = self.inbox.add(
                proposed_by=agent, text=text, reason=reason,
                evidence=never_store.mask(held.text)[:rules.MAX_EVIDENCE_CHARS],
                evidence_at=held.received_at.isoformat(timespec="seconds"),
                event_date=event_date, replaces_id=replaces, similar_id=similar)
        except InboxFull:
            return ("NOT saved: the user's inbox already holds too many of your proposals. "
                    "Ask them to review it first.")
        return (f"NOT saved yet: proposed to the user's inbox ({pid[:8]}) because "
                f"{_WHY.get(reason, reason)}. " + INBOX_HINT)

    # -- remember / update_fact -------------------------------------------------------

    def remember(self, agent: str, text, quote, event_date=None, replaces=None) -> str:
        try:
            text = rules.clean_text(text)
            event_date = rules.valid_day(event_date)
            if replaces is not None:
                replaces = schema.validate_uuid(replaces, "replaces")
        except (ValueError, MemorySystemError) as exc:
            return f"NOT saved: {exc}."
        if never_store.scan(text):
            return ("NOT saved: the text looks like it contains a secret ("
                    + ", ".join(never_store.kinds(text)) + "). Secrets are never stored.")
        held = self.sessions.find_quote(quote, agent)
        if held is None and not self.sessions.hears_from(agent):
            return self._unverified(agent, text, quote, event_date, replaces)
        if held is None:
            return ("NOT saved: `quote` must be the user's own words, copied exactly from "
                    "one of their recent messages in this conversation.")
        # Direct only when the request AND the quoted fact are in the owner's own
        # words, not inside something they pasted or quoted (rules.owner_words).
        explicit = rules.asks_to_remember(held.text) and rules.quote_in_own_words(
            held.text, normalize(quote), normalize)

        def job(store, ready):
            actor = agent_actor(agent)
            view = store.agent_view(actor)
            old = view.get_memory(replaces) if replaces else None
            if old is not None and not old.is_current:
                return "NOT saved: that memory was already replaced; recall it again."
            found = view.hybrid_search(text, limit=5)
            if found.degraded or ready.embedder is None:     # cannot check: let the owner decide
                return self._propose(agent, text, held, "similar",
                                     event_date=event_date, replaces=replaces)
            others = [h.memory for h in found.hits if h.memory.record.id != replaces]
            score, similar_id = rules.closest(ready.embedder, text, others)
            if score >= rules.DUPLICATE:
                return f"Already stored ({similar_id[:8]}): nothing new to save."
            if replaces is None and score >= rules.SIMILAR:
                return self._propose(agent, text, held, "similar",
                                     event_date=event_date, similar=similar_id)
            if not explicit:
                return self._propose(agent, text, held,
                                     "replaces" if replaces else "not_explicit",
                                     event_date=event_date, replaces=replaces)
            return self._write(store, actor, agent, text, held, event_date, old)
        return self._run(job)

    def _unverified(self, agent, text, quote, event_date, replaces) -> str:
        """A hook-less app: the agent's quote cannot be checked, so the owner
        checks it. Never a direct write, and secrets in the quote are refused."""
        if not isinstance(quote, str) or len(normalize(quote)) < MIN_QUOTE_CHARS:
            return ("NOT saved: give `quote`, the user's own words from this "
                    "conversation that state the fact.")
        if never_store.scan(quote):
            return ("NOT saved: the quote looks like it contains a secret. "
                    "Secrets are never stored.")
        held = HeldMessage("", quote, datetime.now(timezone.utc), agent)
        return self._propose(agent, text, held, "unverified", event_date=event_date,
                             replaces=replaces)

    def update_fact(self, agent: str, memory_id, new_text, quote) -> str:
        if not memory_id:
            return "NOT saved: give the id of the memory that changed."
        return self.remember(agent, new_text, quote, replaces=memory_id)

    def _write(self, store, actor, agent, text, held, event_date, old) -> str:
        source_id = store.create_source(
            SERVER_ACTOR, _cmd(), source_type="conversation", speaker_role="user",
            content=never_store.mask(held.text)[:rules.MAX_EVIDENCE_CHARS],
            channel=agent.lower(), occurred_at=held.received_at,
        ).outcome_ids("source")[0]
        fields = rules.memory_fields(text, event_date, source_id, agent)
        if old is None:
            receipt = store.create_memory(actor, _cmd(), **fields)
            verb = "Saved"
        else:
            receipt = store.supersede_memory(actor, _cmd(), old_memory_id=old.record.id,
                                             expected_old_version=old.record.row_version,
                                             **fields)
            verb = "Saved as the new version (the old one is kept as past)"
        memory_id = receipt.outcome_ids("memory")[0]
        try:
            store.sync_embeddings(limit=5)
        except MemorySystemError:
            pass                                   # embedded later by the idle tick
        return f"{verb} to amber memory ({memory_id[:8]})."

    # -- forget / requests / evidence ----------------------------------------------------

    def forget(self, agent: str, memory_id, reason_code=None) -> str:
        try:
            memory_id = schema.validate_uuid(memory_id, "memory_id")
        except MemorySystemError:
            return "NOT done: give the id of the memory to forget."
        if reason_code not in schema.AGENT_REASON_CODES:
            reason_code = "owner_request"

        def job(store, ready):
            actor = agent_actor(agent)
            view = store.agent_view(actor)
            view.get_memory(memory_id)
            if len(view.list_my_deletion_requests(status="pending")) >= MAX_PENDING_REQUESTS:
                return ("NOT done: you already have many deletion requests waiting. "
                        "Ask the user to review them first.")
            request = store.request_deletion(actor, _cmd(), memory_id=memory_id,
                                             action="soft_delete", reason=reason_code)
            return (f"NOT deleted: a deletion request ({request.id[:8]}) was filed and waits "
                    "for the user's approval on their computer (`python -m amber_memory "
                    "requests`). The memory is hidden from you while it waits. Tell the user "
                    "you asked to forget it, never that it was deleted.")
        return self._run(job)

    def my_requests(self, agent: str) -> str:
        def job(store, ready):
            rows = store.agent_view(agent_actor(agent)).list_my_deletion_requests(
                status="pending")
            if not rows:
                return "You have no deletion requests waiting."
            return "Waiting for the user's approval:\n" + "\n".join(
                f"- request {r.id[:8]}: {r.action} of memory {r.target_memory_id[:8]}"
                for r in rows)
        return self._run(job)

    def show_evidence(self, agent: str, memory_id) -> str:
        try:
            memory_id = schema.validate_uuid(memory_id, "memory_id")
        except MemorySystemError:
            return "Give the id of a memory (from a recalled memory)."

        def job(store, ready):
            found = store.agent_view(agent_actor(agent)).evidence(memory_id,
                                                                  include_history=True)
            if not found:
                return "No evidence of that memory is visible to you."
            return GUARD_NOTE + block(
                f"- [{e.evidence_role}] ({e.speaker_role}, "
                f"{(e.occurred_at or e.ingested_at)[:10]}) {one_line(e.content)}"
                for e in found)
        return self._run(job)
