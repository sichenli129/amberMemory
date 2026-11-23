"""The evidence behind a memory, as one agent may see it (``view.evidence``).

An agent could not read ``sources`` before (version 0.5.0). This read gives it
the original words behind a memory it can already see, with the same privacy
rules as every other agent read:

- the memory must be visible to the agent (else the same NotFoundError as for
  an unknown id, so it is not an existence oracle);
- a source is shown only if it is not another agent's: ``agent_id`` is empty
  (shared evidence) or the reading agent's own;
- only the fields an answer needs are returned (role, type, speaker, channel,
  times, content); never ``conversation_id``, ``source_reference``, the
  content hash or metadata.

Read-only. A permanently deleted or erased source has no row any more and is
simply not returned.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional, Tuple

from ... import schema


@dataclass(frozen=True)
class VisibleEvidence:
    """One piece of evidence of a memory, as an agent may see it."""
    source_id: str
    evidence_role: str          # primary / supporting / contradicting / context
    source_type: str
    speaker_role: str
    channel: Optional[str]
    occurred_at: Optional[str]
    ingested_at: str
    content: str


def visible_evidence(view, memory_id: str, *, include_history: bool = False
                     ) -> Tuple[VisibleEvidence, ...]:
    """The evidence of ``memory_id`` that ``view``'s agent may see, primary first."""
    memory_id = schema.validate_uuid(memory_id, "memory_id")
    view.get_memory(memory_id, include_history=include_history)   # visibility gate
    conn = view._store._require_open()
    rows = conn.execute(
        "SELECT s.id, ms.evidence_role, s.source_type, s.speaker_role, s.channel, "
        "s.occurred_at, s.ingested_at, s.content "
        "FROM memory_sources ms JOIN sources s ON s.id = ms.source_id "
        "WHERE ms.memory_id = ? AND (s.agent_id IS NULL OR s.agent_id = ?) "
        "ORDER BY CASE ms.evidence_role WHEN 'primary' THEN 0 ELSE 1 END, "
        "ms.created_at, s.id",
        (memory_id, view.agent_id),
    ).fetchall()
    return tuple(VisibleEvidence(*tuple(row)) for row in rows)
