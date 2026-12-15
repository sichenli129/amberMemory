"""What the server remembers about each Claude Code session, in RAM only.

Per session (Claude Code's ``session_id``):

- the owner's previous message, so a follow-up ("那她呢？") is searched
  together with what came before (design topic 3, detail a);
- the ids of memories already added in this session, so the same memory is
  not added again (topic 3, detail b).

Nothing here is written to disk. A session is forgotten after TTL_SEC without
a message, and at most MAX_SESSIONS are kept (oldest first out). A server
restart forgets everything, which only means one turn without the previous
message and possibly one repeated memory.

- the holding area (M3, topics 4 and 6): the owner's last MAX_HELD typed
  messages with the time they arrived and the app (agent id) whose hook sent
  them. A write tool must quote one of its own app's messages; only a message
  that a saved memory cites is ever written to disk. ``hears_from(agent)`` says
  whether an app's prompt hook delivered anything lately (apps without a hook,
  such as Claude Desktop chat, never do).
"""

import threading
import time
import unicodedata
from collections import OrderedDict, deque
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Optional

TTL_SEC = 24 * 3600
MAX_SESSIONS = 200
MAX_GIVEN = 500
MAX_HELD = 50
MIN_QUOTE_CHARS = 4


def normalize(text: str) -> str:
    """For matching a quote: NFKC, case-folded, whitespace collapsed."""
    return " ".join(unicodedata.normalize("NFKC", text).casefold().split())


@dataclass(frozen=True)
class HeldMessage:
    session_id: str
    text: str
    received_at: datetime          # UTC
    agent: Optional[str] = None    # the app whose hook delivered it


@dataclass
class Session:
    last_recall: Optional[tuple] = None
    previous: Optional[str] = None
    given: set = field(default_factory=set)
    seen: float = 0.0
    agent: Optional[str] = None
    held: deque = field(default_factory=lambda: deque(maxlen=MAX_HELD))


class SessionBook:
    def __init__(self, *, clock=time.monotonic, ttl: float = TTL_SEC,
                 max_sessions: int = MAX_SESSIONS):
        self._clock, self._ttl, self._max = clock, ttl, max_sessions
        self._lock = threading.Lock()
        self._sessions: "OrderedDict[str, Session]" = OrderedDict()

    def _get(self, session_id: str) -> Session:
        now = self._clock()
        for key in [k for k, s in self._sessions.items() if now - s.seen > self._ttl]:
            del self._sessions[key]
        session = self._sessions.pop(session_id, None) or Session()
        session.seen = now
        self._sessions[session_id] = session
        while len(self._sessions) > self._max:
            self._sessions.popitem(last=False)
        return session

    def previous(self, session_id: str) -> Optional[str]:
        with self._lock:
            return self._get(session_id).previous

    def given(self, session_id: str) -> frozenset:
        with self._lock:
            return frozenset(self._get(session_id).given)

    def record_message(self, session_id: str, message: str, *, agent=None,
                       now=None) -> None:
        with self._lock:
            session = self._get(session_id)
            session.previous = message
            session.agent = agent or session.agent
            session.held.append(HeldMessage(session_id, message,
                                            now or datetime.now(timezone.utc), agent))

    def _live(self, agent):
        now = self._clock()
        return [s for s in self._sessions.values() if now - s.seen <= self._ttl
                and (agent is None or s.agent == agent)]

    def hears_from(self, agent: str) -> bool:
        """True when this app's prompt hook delivered a message lately."""
        with self._lock:
            return bool(self._live(agent))

    def find_quote(self, quote: str, agent: Optional[str] = None) -> Optional[HeldMessage]:
        """The newest held owner message that contains ``quote`` (after
        normalize), in the live sessions of ``agent`` (every app's when None).
        None if the quote is too short or absent. An MCP tool call does not say
        which session it belongs to, so all of the app's sessions are searched;
        another app's messages never count."""
        if not isinstance(quote, str):
            return None
        wanted = normalize(quote)
        if len(wanted) < MIN_QUOTE_CHARS:
            return None
        with self._lock:
            best = None
            for session in self._live(agent):
                for held in session.held:
                    if wanted in normalize(held.text) and \
                            (best is None or held.received_at > best.received_at):
                        best = held
            return best

    def last_count(self, session_id, agent):
        with self._lock:
            last = self._get(session_id).last_recall
            return last[1] if last and last[0] == agent else None

    def record_given(self, session_id: str, memory_ids, *, agent=None) -> None:
        with self._lock:
            session = self._get(session_id)
            session.last_recall = (agent, len(memory_ids))
            session.given.update(memory_ids)
            if len(session.given) > MAX_GIVEN:       # a very long session: start afresh
                session.given = set(memory_ids)

    def count(self) -> int:
        with self._lock:
            return len(self._sessions)
