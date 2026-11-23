"""The owner's inbox and reviewer commands (M3), mixed into commands._Cli.

    inbox                     read-only: proposed memories waiting for approval
    approve-proposal ID       write it as a memory (console code)
    reject-proposal ID        drop it; its text leaves the inbox file (console code)
    reviewer on|off           the after-session reviewer (on: console code)
    reviewer-model NAME       claude-cli, claude-cli:<model>, or a deepseek model
                              (console code: it decides where session text goes)

Approving writes with owner authority: the proposal's evidence (the owner's
own words, already passed through the never-store check) becomes the source,
and the memory is created, or supersedes the memory it names. The CLI loads no
model, so the running memory server adds the new memory's vector within a few
minutes (its idle tick); until then only word search finds it.
"""

import uuid

from memory_system import MemoryStore, NotFoundError, inspect_launch

from .. import settings
from ..identity import cli_owner_actor
from ..writer import rules
from ..writer.inbox import Inbox
from .console import _safe, _short


def _cmd() -> str:
    return str(uuid.uuid4())


class InboxCommands:
    """Methods of _Cli; self.say / self.confirm / self.paths come from it."""

    def inbox(self, args) -> int:
        proposals = Inbox(self.paths).list()
        if not proposals:
            self.say("The inbox is empty.")
            return 0
        self.say(f"{len(proposals)} proposal(s) waiting:")
        for p in proposals:
            extra = f"  replaces {p.replaces_id[:8]}" if p.replaces_id else ""
            extra += f"  similar to {p.similar_id[:8]}" if p.similar_id else ""
            day = f"[{p.event_date}] " if p.event_date else ""
            self.say(f"  {p.id[:8]}  by {_safe(p.proposed_by)}  ({_safe(p.reason)}){extra}")
            self.say(f"      memory:  {day}{_short(p.text, 100)}")
            self.say(f"      because you said: {_short(p.evidence, 100)}")
        self.say("Approve with `approve-proposal ID`, reject with `reject-proposal ID`.")
        return 0

    def _proposal(self, prefix):
        proposal = Inbox(self.paths).get(prefix)
        if proposal is None:
            self.say("No single proposal matches that id (give at least 6 characters).")
        return proposal

    def approve_proposal(self, args) -> int:
        proposal = self._proposal(args.proposal_id)
        if proposal is None:
            return 1
        if not inspect_launch(self.paths.database).is_healthy:
            self.say("The memory database is not healthy; nothing was written.")
            return 1
        owner = cli_owner_actor()
        with MemoryStore(self.paths.database) as store:
            old = None
            if proposal.replaces_id:
                try:
                    old = store.get_memory(proposal.replaces_id)
                except NotFoundError:
                    self.say("The memory it would replace no longer exists; reject it instead.")
                    return 1
            self.say("About to save this memory (owner authority):")
            self.say(f"    {_short(proposal.text, 200)}")
            if old is not None:
                self.say(f"replacing (kept as past): {_short(old.text, 200)}")
            if not self.confirm(proposal.id[:6]):
                self.say("Cancelled. Nothing changed.")
                return 1
            source_id = store.create_source(
                owner, _cmd(), source_type="conversation", speaker_role="user",
                content=proposal.evidence, channel="inbox",
                occurred_at=proposal.evidence_at).outcome_ids("source")[0]
            fields = rules.memory_fields(proposal.text, proposal.event_date, source_id,
                                         proposal.proposed_by)
            if old is None:
                receipt = store.create_memory(owner, _cmd(), **fields)
            else:
                receipt = store.supersede_memory(owner, _cmd(), old_memory_id=old.id,
                                                 expected_old_version=old.row_version, **fields)
        Inbox(self.paths).remove(proposal.id)
        self.say(f"Saved ({receipt.outcome_ids('memory')[0][:8]}). The memory server adds "
                 "its meaning vector within a few minutes.")
        return 0

    def reject_proposal(self, args) -> int:
        proposal = self._proposal(args.proposal_id)
        if proposal is None:
            return 1
        Inbox(self.paths).remove(proposal.id)
        self.say("Rejected. Its text was removed from the inbox file.")
        return 0

    def reviewer(self, args) -> int:
        on = args.state == "on"
        settings.set_reviewer(self.paths, on)
        if on:
            self.say(f"Reviewer ON: after each Claude Code session, its text (your and "
                     f"Claude's messages, secrets masked, no tool output) is sent to "
                     f"{settings.extraction_model(self.paths)} for at most 5 proposals per part, "
                     "which wait in your inbox. claude-cli needs `claude` signed in; a "
                     "deepseek model needs the DeepSeek key in secrets.json.")
        else:
            self.say("Reviewer OFF: nothing is sent after sessions.")
        return 0

    def reviewer_model(self, args) -> int:
        name = args.name.strip()
        ok = name == "claude-cli" or (name.startswith("claude-cli:") and len(name) > 11) \
            or name.startswith("deepseek-")
        if not ok or not all(ch.isalnum() or ch in "-.:_" for ch in name):
            self.say("Not changed: use claude-cli, claude-cli:<model> (for example "
                     "claude-cli:sonnet), or a deepseek model name.")
            return 1
        settings.set_extraction_model(self.paths, name)
        where = "Anthropic (your Claude Code sign-in)" if name.startswith("claude-cli") \
            else "DeepSeek (needs its key in secrets.json)"
        self.say(f"Reviewer model: {name}. Session text will go to {where}.")
        return 0
