"""The shared owner actions (amber_memory/owner/) that the console and the
Control UI both call. Temporary runtime folder, synthetic text."""

import unittest

from amber_memory.identity import cli_owner_actor
from amber_memory.owner import OwnerActionError, deletions, notes, proposals
from amber_memory.writer.inbox import Inbox
from memory_system import ConflictError, MemoryStore
from tests.clikit import CliTestBase


class OwnerActionTests(CliTestBase):
    def setUp(self):
        super().setUp()
        self.run_cli("init")
        self.owner = cli_owner_actor()

    def store(self):
        return MemoryStore(self.paths.database)

    def add(self, *texts):
        with self.store() as store:
            return notes.add_notes(store, self.owner, [(t, None) for t in texts])

    def test_fresh_notes_skip_existing_empty_and_repeated(self):
        self.add("Owner likes green tea.")
        with self.store() as store:
            fresh, skipped = notes.fresh_notes(
                store, [("Owner likes green tea.", None), ("  ", None),
                        (" Owner runs on Sundays. ", "2026-11-01"),
                        ("Owner runs on Sundays.", None)])
        self.assertEqual(fresh, [("Owner runs on Sundays.", "2026-11-01")])
        self.assertEqual(skipped, 3)

    def test_add_notes_writes_dated_and_private_memories(self):
        with self.store() as store:
            first, second = notes.add_notes(
                store, self.owner, [("Owner moved flat.", "2026-10-02"),
                                    ("Owner prefers tabs.", None)],
                private_to="claude-code", channel="ui")
            a, b = store.get_memory(first), store.get_memory(second)
        self.assertEqual(a.memory_type, "episodic")
        self.assertEqual(b.scope_type, "agent_private")
        self.assertEqual(b.agent_id, "claude-code")
        with self.assertRaises(ValueError):
            notes.check_private_to("not an id!")

    def test_approving_a_proposal_writes_and_empties_the_inbox(self):
        pid = Inbox(self.paths).add(proposed_by="librarian", text="Owner owns a cat.",
                                    evidence="I have a cat", reason="librarian")
        proposal = Inbox(self.paths).get(pid)
        with self.store() as store:
            preview = proposals.preview_proposal(store, proposal)
            memory_id = proposals.approve_proposal(store, self.paths, self.owner, preview)
            self.assertEqual(store.get_memory(memory_id).text, "Owner owns a cat.")
        self.assertEqual(Inbox(self.paths).count(), 0)

    def test_a_proposal_replacing_a_gone_memory_cannot_be_approved(self):
        old = self.add("Owner lives in Shanghai.")[0]
        pid = Inbox(self.paths).add(proposed_by="librarian", text="Owner lives in Singapore.",
                                    evidence="moved to Singapore", reason="replaces",
                                    replaces_id=old)
        with self.store() as store:
            preview = proposals.preview_proposal(store, Inbox(self.paths).get(pid))
            self.assertEqual(preview.old_text, "Owner lives in Shanghai.")
            new = proposals.approve_proposal(store, self.paths, self.owner, preview)
            self.assertTrue(store.get_memory(new).text.endswith("Singapore."))
        pid = Inbox(self.paths).add(proposed_by="librarian", text="Owner lives in Tokyo.",
                                    evidence="x", reason="replaces",
                                    replaces_id="00000000-0000-4000-8000-000000000000")
        with self.store() as store, self.assertRaises(OwnerActionError):
            proposals.preview_proposal(store, Inbox(self.paths).get(pid))

    def test_soft_delete_restore_and_correct(self):
        memory_id = self.add("Owner drinks cofee.")[0]
        with self.store() as store:
            v = store.get_memory(memory_id).row_version
            deletions.correct(store, self.owner, memory_id, "Owner drinks coffee.", v)
            preview = deletions.preview_own(store, self.paths, memory_id, "soft_delete")
            deletions.delete_own(store, self.owner, preview, "test")
            hidden = store.get_memory(memory_id, include_hidden=True)
            self.assertIsNotNone(hidden.deleted_at)
            with self.assertRaises(OwnerActionError):
                deletions.preview_own(store, self.paths, memory_id, "soft_delete")
            deletions.restore(store, self.owner, memory_id, hidden.row_version)
            self.assertEqual(store.get_memory(memory_id).text, "Owner drinks coffee.")

    def test_hard_delete_needs_a_fresh_preview(self):
        memory_id = self.add("Owner's old note.")[0]
        with self.store() as store:
            preview = deletions.preview_own(store, self.paths, memory_id, "hard_delete")
            self.assertTrue(any("PERMANENT" in n for n in preview.notes))
            deletions.delete_own(store, self.owner, preview, "owner asked")
            self.assertEqual(store.list_memories(include_deleted=True), ())
            with self.assertRaises(Exception):
                deletions.delete_own(store, self.owner, preview, "again")

    def test_a_request_preview_matches_and_already_decided_requests_stop(self):
        memory_id, request = self.seed_request()
        request_id = request.id
        with self.store() as store:
            preview = deletions.preview_request(store, self.paths, request_id)
            self.assertEqual(preview.memory_id, memory_id)
            self.assertEqual(preview.requested_by, "Ivy")
            deletions.reject_request(store, self.owner, request_id)
            with self.assertRaises(OwnerActionError):
                deletions.preview_request(store, self.paths, request_id)


if __name__ == "__main__":
    unittest.main()
