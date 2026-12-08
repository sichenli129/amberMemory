"""The owner's inbox: proposed memories waiting for approval (design 7.4).

A small SQLite file in the runtime folder (``inbox.sqlite3``), separate from
the memory database, so ``memory_system`` needs no "proposed" state and no
schema change. A proposal holds what an approval needs: the memory text, an
optional event day, the memory it would replace, and the owner's own words it
cites (already passed through the never-store check), plus who proposed it.

Approving runs the normal owner write (cli/inbox_commands.py); approving or
rejecting deletes the row, so rejected text does not stay on disk. Only trusted
host code uses this module; the memory server only adds proposals.
"""

import os
import sqlite3
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Optional

from ..paths import MemoryPaths

INBOX_FILE = "inbox.sqlite3"
MAX_PENDING_PER_PROPOSER = 50

_SCHEMA = """
CREATE TABLE IF NOT EXISTS proposals (
    id           TEXT PRIMARY KEY,
    created_at   TEXT NOT NULL,
    proposed_by  TEXT NOT NULL,
    text         TEXT NOT NULL,
    event_date   TEXT,
    replaces_id  TEXT,
    evidence     TEXT NOT NULL,
    evidence_at  TEXT,
    reason       TEXT NOT NULL,
    similar_id   TEXT
)
"""


@dataclass(frozen=True)
class Proposal:
    id: str
    created_at: str
    proposed_by: str          # an agent id, or "reviewer"
    text: str
    event_date: Optional[str]
    replaces_id: Optional[str]
    evidence: str             # the owner's words this memory rests on
    evidence_at: Optional[str]
    reason: str               # why it waits: not_explicit, similar, replaces, reviewer,
                              # unverified (an app without a prompt hook)
    similar_id: Optional[str]


class InboxFull(Exception):
    """This proposer already has MAX_PENDING_PER_PROPOSER waiting."""


def inbox_path(paths: MemoryPaths) -> str:
    return os.path.join(paths.home, INBOX_FILE)


class Inbox:
    def __init__(self, paths: MemoryPaths):
        self._path = inbox_path(paths)

    def _connect(self) -> sqlite3.Connection:
        os.makedirs(os.path.dirname(self._path), exist_ok=True)
        conn = sqlite3.connect(self._path, timeout=5.0)
        conn.execute("PRAGMA secure_delete = ON")
        conn.execute(_SCHEMA)
        return conn

    def add(self, *, proposed_by: str, text: str, evidence: str, reason: str,
            event_date: Optional[str] = None, replaces_id: Optional[str] = None,
            similar_id: Optional[str] = None, evidence_at: Optional[str] = None) -> str:
        conn = self._connect()
        try:
            with conn:
                pending = conn.execute("SELECT count(*) FROM proposals WHERE proposed_by = ?",
                                       (proposed_by,)).fetchone()[0]
                if pending >= MAX_PENDING_PER_PROPOSER:
                    raise InboxFull(proposed_by)
                same = conn.execute("SELECT id FROM proposals WHERE text = ?", (text,)).fetchone()
                if same:
                    return same[0]                       # already waiting
                proposal_id = str(uuid.uuid4())
                conn.execute(
                    "INSERT INTO proposals VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (proposal_id, datetime.now(timezone.utc).isoformat(timespec="seconds"),
                     proposed_by, text, event_date, replaces_id, evidence, evidence_at,
                     reason, similar_id))
            return proposal_id
        finally:
            conn.close()

    def list(self) -> list:
        conn = self._connect()
        try:
            rows = conn.execute("SELECT * FROM proposals ORDER BY created_at, id").fetchall()
        finally:
            conn.close()
        return [Proposal(*row) for row in rows]

    def get(self, proposal_id: str) -> Optional[Proposal]:
        """By full id or by a unique prefix of at least 6 characters."""
        if not isinstance(proposal_id, str) or len(proposal_id) < 6:
            return None
        matches = [p for p in self.list() if p.id.startswith(proposal_id)]
        return matches[0] if len(matches) == 1 else None

    def remove(self, proposal_id: str) -> bool:
        conn = self._connect()
        try:
            with conn:
                cur = conn.execute("DELETE FROM proposals WHERE id = ?", (proposal_id,))
            conn.execute("VACUUM")                       # rejected text leaves the file
            return cur.rowcount == 1
        finally:
            conn.close()

    def count(self) -> int:
        conn = self._connect()
        try:
            return conn.execute("SELECT count(*) FROM proposals").fetchone()[0]
        finally:
            conn.close()
