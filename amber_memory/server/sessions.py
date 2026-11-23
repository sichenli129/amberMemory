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
  messages with the time they arrived. A write tool must quote one of them;
  only a message that a saved memory cites is ever written to disk.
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


@dataclass
class Session:
    previous: Optional[str] = None
    given: set = field(default_factory=set)
    seen: float = 0.0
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

    def record_message(self, session_id: str, message: str, *, now=None) -> None:
        with self._lock:
            session = self._get(session_id)
            session.previous = message
            session.held.append(HeldMessage(session_id, message,
                                            now or datetime.now(timezone.utc)))

    def find_quote(self, quote: str) -> Optional[HeldMessage]:
        """The newest held owner message, in any live session, that contains
        ``quote`` (after normalize). None if the quote is too short or absent.
        An MCP tool call does not say which Claude Code session it belongs to,
        so every live session's messages are searched."""
        if not isinstance(quote, str):
            return None
        wanted = normalize(quote)
        if len(wanted) < MIN_QUOTE_CHARS:
            return None
        with self._lock:
            now = self._clock()
            best = None
            for session in self._sessions.values():
                if now - session.seen > self._ttl:
                    continue
                for held in session.held:
                    if wanted in normalize(held.text) and \
                            (best is None or held.received_at > best.received_at):
                        best = held
            return best

    def record_given(self, session_id: str, memory_ids) -> None:
        with self._lock:
            session = self._get(session_id)
            session.given.update(memory_ids)
            if len(session.given) > MAX_GIVEN:       # a very long session: start afresh
                session.given = set(memory_ids)

    def count(self) -> int:
        with self._lock:
            return len(self._sessions)
