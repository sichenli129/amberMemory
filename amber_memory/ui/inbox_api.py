"""The inbox (proposed memories) and agents' deletion requests in the Control
UI (mixed into backend.Backend). Approving uses the same owner actions as the
console's approve-proposal and approve."""

from ..identity import ui_owner_actor
from ..owner import OwnerActionError, deletions, proposals
from ..writer.inbox import Inbox


def proposal_dict(p) -> dict:
    return {"id": p.id, "created_at": p.created_at, "proposed_by": p.proposed_by,
            "text": p.text, "event_date": p.event_date, "replaces_id": p.replaces_id,
            "similar_id": p.similar_id, "evidence": p.evidence,
            "evidence_at": p.evidence_at, "reason": p.reason}


class InboxApi:
    def list_proposals(self) -> list:
        items = [proposal_dict(p) for p in Inbox(self._paths).list()]
        if items and self._healthy():
            with self._store() as store:
                for item in items:
                    for key in ("replaces_id", "similar_id"):
                        item[key.replace("_id", "_text")] = _text_of(store, item[key])
        return items

    def preview_proposal(self, proposal_id) -> dict:
        proposal = self._proposal(proposal_id)
        with self._store() as store:
            preview = proposals.preview_proposal(store, proposal)
        token = self._previews.put("proposal", preview)
        return {"token": token, "text": proposal.text, "old_text": preview.old_text}

    def confirm_proposal(self, token) -> dict:
        preview = self._previews.take(token, "proposal")
        if Inbox(self._paths).get(preview.proposal.id) is None:
            raise OwnerActionError("This proposal is no longer in the inbox.")
        with self._store() as store:
            memory_id = proposals.approve_proposal(store, self._paths, ui_owner_actor(),
                                                   preview)
        return {"id": memory_id}

    def reject_proposal(self, proposal_id) -> dict:
        proposal = self._proposal(proposal_id)
        Inbox(self._paths).remove(proposal.id)
        return {"removed": proposal.id}

    def _proposal(self, proposal_id):
        proposal = Inbox(self._paths).get(proposal_id) if isinstance(proposal_id, str) else None
        if proposal is None or proposal.id != proposal_id:
            raise OwnerActionError("This proposal is no longer in the inbox.")
        return proposal

    # -- agents' deletion requests ---------------------------------------------

    def list_requests(self) -> list:
        with self._store() as store:
            rows = store.list_deletion_requests(status="pending")
            return [{"id": r.id, "action": r.action, "requested_by": r.requested_by_id,
                     "reason": r.reason, "memory_id": r.target_memory_id,
                     "memory_text": _text_of(store, r.target_memory_id),
                     "requested_at": r.created_at} for r in rows]

    def preview_request(self, request_id) -> dict:
        with self._store() as store:
            preview = deletions.preview_request(store, self._paths, request_id)
        token = self._previews.put("request", preview)
        return {"token": token, "text": preview.memory_text, "action": preview.action,
                "requested_by": preview.requested_by, "reason": preview.reason,
                "notes": list(preview.notes)}

    def confirm_request(self, token) -> dict:
        preview = self._previews.take(token, "request")
        with self._store() as store:
            deletions.approve_request(store, ui_owner_actor(), preview,
                                      reason="approved in the Control UI")
        return {"action": preview.action}

    def reject_request(self, request_id) -> dict:
        with self._store() as store:
            deletions.reject_request(store, ui_owner_actor(), request_id,
                                     reason="rejected in the Control UI")
        return {"rejected": request_id}


def _text_of(store, memory_id):
    if not memory_id:
        return None
    try:
        return store.get_memory(memory_id, include_hidden=True).text
    except Exception:
        return None
