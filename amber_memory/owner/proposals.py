"""Approving an inbox proposal: the owner's own words become the evidence
source and the memory is created, or supersedes the memory it names."""

import uuid
from dataclasses import dataclass
from typing import Optional

from memory_system import MemoryStore, NotFoundError, inspect_launch

from ..writer import rules
from ..writer.inbox import Inbox, Proposal
from . import OwnerActionError


@dataclass(frozen=True)
class ProposalPreview:
    proposal: Proposal
    old_text: Optional[str]       # the memory it replaces (kept as the past), if any
    old_version: Optional[int]


def _cmd() -> str:
    return str(uuid.uuid4())


def preview_proposal(store: MemoryStore, proposal: Proposal) -> ProposalPreview:
    if not proposal.replaces_id:
        return ProposalPreview(proposal, None, None)
    try:
        old = store.get_memory(proposal.replaces_id)
    except NotFoundError:
        raise OwnerActionError("The memory it would replace no longer exists; "
                               "reject it instead.")
    return ProposalPreview(proposal, old.text, old.row_version)


def approve_proposal(store: MemoryStore, paths, owner, preview: ProposalPreview) -> str:
    """Write the previewed proposal; returns the new memory id. The proposal
    leaves the inbox only after the write succeeded."""
    proposal = preview.proposal
    source_id = store.create_source(
        owner, _cmd(), source_type="conversation", speaker_role="user",
        content=proposal.evidence, channel="inbox",
        occurred_at=proposal.evidence_at).outcome_ids("source")[0]
    fields = rules.memory_fields(proposal.text, proposal.event_date, source_id,
                                 proposal.proposed_by)
    if preview.old_version is None:
        receipt = store.create_memory(owner, _cmd(), **fields)
    else:
        receipt = store.supersede_memory(owner, _cmd(), old_memory_id=proposal.replaces_id,
                                         expected_old_version=preview.old_version, **fields)
    Inbox(paths).remove(proposal.id)
    return receipt.outcome_ids("memory")[0]


def require_healthy(paths) -> None:
    if not inspect_launch(paths.database).is_healthy:
        raise OwnerActionError("The memory database is not healthy; nothing was written.")
