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

M3 extends this with the holding area of typed messages (topic 4/6).
"""

import threading
import time
from collections import OrderedDict
from dataclasses import dataclass, field
from typing import Optional

TTL_SEC = 24 * 3600
MAX_SESSIONS = 200
MAX_GIVEN = 500


@dataclass
class Session:
    previous: Optional[str] = None
    given: set = field(default_factory=set)
    seen: float = 0.0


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

    def record_message(self, session_id: str, message: str) -> None:
        with self._lock:
            self._get(session_id).previous = message

    def record_given(self, session_id: str, memory_ids) -> None:
        with self._lock:
            session = self._get(session_id)
            session.given.update(memory_ids)
            if len(session.given) > MAX_GIVEN:       # a very long session: start afresh
                session.given = set(memory_ids)

    def count(self) -> int:
        with self._lock:
            return len(self._sessions)
