"""Deleting memories: agents' deletion requests, and the owner's own soft
delete, restore and permanent (hard) delete. Every change has a preview that
names what will happen, built here so the console and the window agree."""

import uuid
from dataclasses import dataclass
from typing import Optional

from memory_system import MemoryStore, list_backups

from . import OwnerActionError


def _cmd() -> str:
    return str(uuid.uuid4())


@dataclass(frozen=True)
class DeletionPreview:
    memory_id: str
    memory_text: str
    memory_version: int
    action: str                     # soft_delete or hard_delete
    notes: tuple                    # plain sentences for the owner
    plan: Optional[object] = None   # HardDeletePlan for a hard delete
    request_id: Optional[str] = None
    requested_by: Optional[str] = None
    reason: Optional[str] = None


def _notes_for(store: MemoryStore, paths, memory, action, plan) -> list:
    notes = []
    replaced = [l for l in store.list_memory_links(memory.id, direction="outgoing")
                if l.link_type == "supersedes"]
    if replaced and action == "soft_delete":
        notes.append(f"This memory replaced {len(replaced)} older version(s). After a "
                     "soft delete the older version becomes current again (restoring "
                     "this memory reverses that).")
    if action == "hard_delete":
        notes.append(f"PERMANENT deletion of {len(plan.memory_group)} memory(ies); "
                     f"{len(plan.retained_source_ids)} evidence source(s) are kept.")
        if plan.archived_older_ids:
            notes.append(f"{len(plan.archived_older_ids)} older version(s) this memory "
                         "replaced will be ARCHIVED (not deleted), so they do not "
                         "silently become current again.")
        count = len(list_backups(paths.backups, paths.database,
                                 database_id=store.get_database_info().database_id))
        if count:
            notes.append(f"WARNING: {count} backup(s) still contain this memory. "
                         "After approving, run `prune-backups --keep 0` to purge them.")
    return notes


def preview_request(store: MemoryStore, paths, request_id: str) -> DeletionPreview:
    req = store.get_deletion_request(request_id)
    if req.status != "pending":
        raise OwnerActionError(f"Request is already {req.status}.")
    mem = store.get_memory(req.target_memory_id, include_hidden=True)
    plan = store.inspect_hard_delete(mem.id) if req.action == "hard_delete" else None
    notes = []
    if mem.row_version != req.target_row_version:
        notes.append("WARNING: this memory changed since the request was filed "
                     f"(v{req.target_row_version} -> v{mem.row_version}). "
                     "Review the current text.")
    notes += _notes_for(store, paths, mem, req.action, plan)
    return DeletionPreview(mem.id, mem.text, mem.row_version, req.action, tuple(notes),
                           plan, req.id, req.requested_by_id, req.reason)


def approve_request(store: MemoryStore, owner, preview: DeletionPreview,
                    reason: Optional[str] = None) -> None:
    store.approve_deletion_request(owner, _cmd(), request_id=preview.request_id,
                                   expected_version=preview.memory_version,
                                   reason=reason, plan=preview.plan)


def reject_request(store: MemoryStore, owner, request_id: str,
                   reason: Optional[str] = None) -> None:
    store.reject_deletion_request(owner, _cmd(), request_id=request_id, reason=reason)


def preview_own(store: MemoryStore, paths, memory_id: str, action: str) -> DeletionPreview:
    """The owner's own soft or hard delete of one memory (no agent request)."""
    if action not in ("soft_delete", "hard_delete"):
        raise OwnerActionError("Unknown delete action.")
    mem = store.get_memory(memory_id, include_hidden=True)
    if action == "soft_delete" and mem.deleted_at is not None:
        raise OwnerActionError("This memory is already deleted.")
    plan = store.inspect_hard_delete(mem.id) if action == "hard_delete" else None
    notes = _notes_for(store, paths, mem, action, plan)
    return DeletionPreview(mem.id, mem.text, mem.row_version, action, tuple(notes), plan)


def delete_own(store: MemoryStore, owner, preview: DeletionPreview, reason: str) -> None:
    if preview.request_id is not None:
        raise OwnerActionError("Use approve_request for an agent's request.")
    if preview.action == "soft_delete":
        store.soft_delete_memory(owner, _cmd(), memory_id=preview.memory_id,
                                 expected_version=preview.memory_version, reason=reason)
    else:
        store.hard_delete_memory(owner, _cmd(), plan=preview.plan, reason=reason)


def restore(store: MemoryStore, owner, memory_id: str, expected_version: int) -> None:
    store.restore_memory(owner, _cmd(), memory_id=memory_id,
                         expected_version=expected_version, reason="restored by the owner")


def correct(store: MemoryStore, owner, memory_id: str, new_text: str,
            expected_version: int) -> None:
    """A meaning-preserving fix (a typo). A changed fact is a new memory that
    supersedes the old one, which the Librarian can propose."""
    store.correct_memory_text(owner, _cmd(), memory_id=memory_id, new_text=new_text,
                              expected_version=expected_version,
                              reason="corrected by the owner")
