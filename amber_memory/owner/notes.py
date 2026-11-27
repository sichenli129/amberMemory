"""Adding memories by hand (the console's `add`, the UI's Add form, and the
Librarian's import after the owner picks which proposals to keep)."""

import uuid

from memory_system import MemoryStore, ValidationError, schema

from ..identity import agent_actor


def fresh_notes(store: MemoryStore, notes) -> tuple:
    """(new notes, how many skipped): normalized, without empty texts, texts
    that are already a current memory, or repeats within ``notes``."""
    existing = {m.text for m in store.list_memories(limit=100_000)}
    fresh, seen = [], set()
    for text, day in notes:
        normalized = schema.normalize_text(text)
        if normalized and normalized not in existing and normalized not in seen:
            seen.add(normalized)
            fresh.append((normalized, day))
    return fresh, len(notes) - len(fresh)


def check_private_to(agent_id) -> None:
    """ValueError when ``agent_id`` is given but not a valid agent id."""
    if agent_id:
        try:
            agent_actor(agent_id)
        except ValidationError:
            raise ValueError(f"not a valid agent id: {str(agent_id)[:40]!r}")


def add_notes(store: MemoryStore, owner, notes, *, private_to=None,
              channel: str = "cli") -> list:
    """Write each (text, day or None) as a memory about the owner with its own
    hand-written evidence source. Returns the new memory ids."""
    ids = []
    for text, day in notes:
        source = store.create_source(
            owner, str(uuid.uuid4()), source_type="manual_import",
            speaker_role="user", content=text, channel=channel,
        ).outcome_ids("source")[0]
        fields = dict(
            text=text, memory_type="semantic", subject_type="user",
            subject_id="owner", attributed_to="user", scope_type="shared",
            content_mode="factual", epistemic_status="asserted",
            event_status="not_applicable", evidence=[(source, "primary")])
        if day:
            fields.update(memory_type="episodic", event_status="completed",
                          event_at=day + "T00:00:00Z", event_time_precision="day")
        if private_to:
            fields.update(scope_type="agent_private", agent_id=private_to)
        receipt = store.create_memory(owner, str(uuid.uuid4()), **fields)
        ids.append(receipt.outcome_ids("memory")[0])
    return ids
