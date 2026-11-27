"""What the Librarian may see: the memories visible to the agent "librarian"
(shared memories plus its own private ones; never another app's private
memories), as numbered lines m1, m2, ... The model refers to memories only by
these short names, so it cannot point at a memory it was not shown, and the
host maps a name back to the real id.
"""

from dataclasses import dataclass, field

from memory_system import MemoryStore

from ...identity import agent_actor

LIBRARIAN = "librarian"
MAX_CONTEXT_CHARS = 40_000
MAX_LISTED = 2_000


@dataclass
class MemoryContext:
    lines: list = field(default_factory=list)
    ids: dict = field(default_factory=dict)        # "m3" -> memory id
    texts: dict = field(default_factory=dict)      # "m3" -> memory text
    left_out: int = 0

    def block(self) -> str:
        if not self.lines:
            return "(no memories yet)"
        extra = (f"\n({self.left_out} older memories not shown here.)" if self.left_out else "")
        return "\n".join(self.lines) + extra


def build(store: MemoryStore, question: str = "") -> MemoryContext:
    """Memories matching ``question`` first (full-text), then the newest, until
    MAX_CONTEXT_CHARS."""
    view = store.agent_view(agent_actor(LIBRARIAN))
    everything = list(view.list_memories(limit=MAX_LISTED))
    everything.sort(key=lambda v: v.record.created_at, reverse=True)
    first = []
    if question.strip():
        try:
            first = [hit.memory for hit in view.search(question.strip()[:200], limit=30)]
        except Exception:
            first = []
    ordered, seen = [], set()
    for visible in first + everything:
        if visible.record.id not in seen:
            seen.add(visible.record.id)
            ordered.append(visible.record)
    context, used = MemoryContext(), 0
    for record in ordered:
        name = f"m{len(context.lines) + 1}"
        day = f" (day {record.event_at[:10]})" if record.event_at else ""
        line = f"[{name}]{day} {record.text}"
        if used + len(line) > MAX_CONTEXT_CHARS:
            context.left_out = len(ordered) - len(context.lines)
            break
        used += len(line) + 1
        context.lines.append(line)
        context.ids[name] = record.id
        context.texts[name] = record.text
    return context
