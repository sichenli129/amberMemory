"""Browsing and changing memories in the Control UI (mixed into backend.Backend).

Search here is full-text only: the window loads no embedding model (that
would take seconds and about a gigabyte of memory). New memories get their
meaning vector from the running memory server within a few minutes.
"""

from memory_system import MemoryStore

from ..identity import ui_owner_actor
from ..owner import OwnerActionError, deletions
from ..owner import notes as notes_action
from ..writer import rules

MAX_LIST = 500


def memory_dict(m, current=True) -> dict:
    return {
        "id": m.id, "text": m.text, "type": m.memory_type, "scope": m.scope_type,
        "agent": m.agent_id, "version": m.row_version, "created_at": m.created_at,
        "updated_at": m.updated_at, "event_at": m.event_at, "deleted": m.deleted_at is not None,
        "archived": m.archived_at is not None, "current": current,
        "written_by": _written_by(m),
    }


def _written_by(m):
    try:
        value = m.metadata().get("written_by")
    except ValueError:
        return None
    return value if isinstance(value, str) else None


class MemoriesApi:
    def list_memories(self, show_hidden=False, limit=200) -> list:
        limit = max(1, min(int(limit), MAX_LIST))
        hidden = bool(show_hidden)
        with self._store() as store:
            rows = store.list_memories(
                limit=limit, include_deleted=hidden, include_archived=hidden,
                include_expired=hidden, include_superseded=hidden,
                include_pending_deletion=hidden)
        return sorted((memory_dict(m) for m in rows), key=lambda d: d["created_at"],
                      reverse=True)

    def search_memories(self, query, show_history=False) -> list:
        if not isinstance(query, str) or not query.strip():
            return []
        with self._store() as store:
            hits = store.search_memories(query.strip()[:200], include_history=bool(show_history),
                                         limit=50)
        return [dict(memory_dict(h.memory.record, h.memory.is_current), score=round(h.score, 2))
                for h in hits]

    def evidence(self, memory_id) -> dict:
        with self._store() as store:
            memory = store.get_memory(memory_id, include_hidden=True)
            pieces = []
            for bridge in store.list_memory_sources(memory.id):
                source = store.get_source(bridge.source_id)
                pieces.append({"role": bridge.evidence_role, "type": source.source_type,
                               "speaker": source.speaker_role, "channel": source.channel,
                               "at": source.occurred_at or source.ingested_at,
                               "content": source.content})
        return {"memory": memory_dict(memory), "evidence": pieces}

    # -- adding by hand ---------------------------------------------------------

    def preview_add(self, text, day=None, private_to=None) -> dict:
        text = rules.clean_text(text)
        day = rules.valid_day(day) if day else None
        private_to = (private_to or "").strip() or None
        notes_action.check_private_to(private_to)
        with self._store() as store:
            fresh, _ = notes_action.fresh_notes(store, [(text, day)])
        if not fresh:
            raise OwnerActionError("This is already a memory.")
        token = self._previews.put("add", (fresh, private_to))
        return {"token": token, "text": fresh[0][0], "day": day,
                "scope": f"private to {private_to}" if private_to else "shared"}

    def confirm_add(self, token) -> dict:
        fresh, private_to = self._previews.take(token, "add")
        with self._store() as store:
            ids = notes_action.add_notes(store, ui_owner_actor(), fresh,
                                         private_to=private_to, channel="ui")
        return {"id": ids[0]}

    # -- fixing and deleting ----------------------------------------------------

    def correct_memory(self, memory_id, new_text, version) -> dict:
        new_text = rules.clean_text(new_text)
        with self._store() as store:
            deletions.correct(store, ui_owner_actor(), memory_id, new_text, int(version))
            return memory_dict(store.get_memory(memory_id))

    def preview_delete(self, memory_id, action) -> dict:
        with self._store() as store:
            preview = deletions.preview_own(store, self._paths, memory_id, action)
        token = self._previews.put("delete", preview)
        return {"token": token, "text": preview.memory_text, "action": preview.action,
                "notes": list(preview.notes)}

    def confirm_delete(self, token) -> dict:
        preview = self._previews.take(token, "delete")
        reason = "deleted by the owner in the Control UI"
        with self._store() as store:
            deletions.delete_own(store, ui_owner_actor(), preview, reason)
        return {"action": preview.action}

    def restore_memory(self, memory_id, version) -> dict:
        with self._store() as store:
            deletions.restore(store, ui_owner_actor(), memory_id, int(version))
            return memory_dict(store.get_memory(memory_id))

    def _store(self) -> MemoryStore:
        self._require_healthy()
        return MemoryStore(self._paths.database)
