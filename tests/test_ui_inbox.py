"""Control UI: inbox proposals and agents' deletion requests."""

import unittest

from amber_memory.writer.inbox import Inbox
from tests.uikit import UiTestBase


class UiInboxTests(UiTestBase):
    def propose(self, text="Owner is allergic to peanuts.", **extra):
        return Inbox(self.paths).add(proposed_by="reviewer", text=text,
                                     evidence="I am allergic to peanuts", reason="reviewer",
                                     **extra)

    def test_approving_a_proposal_through_a_preview(self):
        pid = self.propose()
        listed = self.call("list_proposals")
        self.assertEqual(listed[0]["evidence"], "I am allergic to peanuts")
        preview = self.call("preview_proposal", pid)
        memory_id = self.call("confirm_proposal", preview["token"])["id"]
        self.assertEqual(self.call("list_proposals"), [])
        memories = self.call("list_memories")
        self.assertEqual(memories[0]["id"], memory_id)
        self.assertEqual(memories[0]["written_by"], "reviewer")

    def test_a_replacing_proposal_shows_the_old_text(self):
        old = self.add("Owner lives in Shanghai.")
        pid = self.propose("Owner lives in Singapore.", replaces_id=old)
        self.assertEqual(self.call("list_proposals")[0]["replaces_text"],
                         "Owner lives in Shanghai.")
        preview = self.call("preview_proposal", pid)
        self.assertEqual(preview["old_text"], "Owner lives in Shanghai.")
        self.call("confirm_proposal", preview["token"])
        self.assertEqual([m["text"] for m in self.call("list_memories")],
                         ["Owner lives in Singapore."])

    def test_reject_and_prefixes_are_not_enough(self):
        pid = self.propose()
        self.assertIn("no longer", self.fails("preview_proposal", pid[:8]))
        self.call("reject_proposal", pid)
        self.assertEqual(Inbox(self.paths).count(), 0)
        self.assertIn("no longer", self.fails("reject_proposal", pid))

    def test_a_proposal_rejected_after_its_preview_is_not_written(self):
        pid = self.propose()
        preview = self.call("preview_proposal", pid)
        self.call("reject_proposal", pid)
        self.assertIn("no longer", self.fails("confirm_proposal", preview["token"]))
        self.assertEqual(self.call("list_memories"), [])

    def test_deletion_requests(self):
        memory_id, request = self.seed_request(action="hard_delete")
        listed = self.call("list_requests")
        self.assertEqual(listed[0]["requested_by"], "Ivy")
        self.assertEqual(listed[0]["memory_text"], "Synthetic fact to forget.")
        preview = self.call("preview_request", request.id)
        self.assertTrue(any("PERMANENT" in n for n in preview["notes"]))
        self.call("confirm_request", preview["token"])
        self.assertEqual(self.call("list_requests"), [])
        other_memory, other = self.seed_request(text="Another synthetic fact.")
        self.call("reject_request", other.id)
        self.assertEqual(self.call("list_requests"), [])
        self.assertEqual([m["id"] for m in self.call("list_memories")], [other_memory])


if __name__ == "__main__":
    unittest.main()
