"""The holding area (server RAM) and the owner's inbox (a small file in the
runtime folder). Temporary folders, synthetic text."""

import os
import unittest
from datetime import datetime, timedelta, timezone

from amber_memory.server.sessions import SessionBook
from amber_memory.writer.inbox import Inbox, InboxFull, MAX_PENDING_PER_PROPOSER, inbox_path
from tests.clikit import CliTestBase


class Clock:
    def __init__(self):
        self.now = 0.0

    def __call__(self):
        return self.now


class HoldingAreaTests(unittest.TestCase):
    def test_a_quote_is_found_in_the_owners_recent_messages(self):
        book = SessionBook()
        book.record_message("a", "记住：我对青霉素过敏，看病时要说")
        book.record_message("b", "Remember that I  moved to   Clementi.")
        self.assertEqual(book.find_quote("我对青霉素过敏").session_id, "a")
        self.assertEqual(book.find_quote("i moved to clementi").session_id, "b")  # case, spaces
        self.assertIsNone(book.find_quote("我对猫过敏"))
        self.assertIsNone(book.find_quote("我对"))                 # too short
        self.assertIsNone(book.find_quote(None))

    def test_the_newest_matching_message_wins_and_old_ones_expire(self):
        clock = Clock()
        book = SessionBook(clock=clock, ttl=100)
        old = datetime(2026, 11, 1, tzinfo=timezone.utc)
        book.record_message("a", "I like oolong tea", now=old)
        book.record_message("b", "I like oolong tea, really", now=old + timedelta(hours=1))
        self.assertEqual(book.find_quote("like oolong").session_id, "b")
        clock.now = 150
        self.assertIsNone(book.find_quote("like oolong"))          # sessions expired


    def test_a_quote_only_counts_for_the_app_whose_hook_sent_it(self):
        book = SessionBook()
        book.record_message("a", "I moved to Clementi", agent="claude-code")
        self.assertEqual(book.find_quote("moved to clementi", "claude-code").agent,
                         "claude-code")
        self.assertIsNone(book.find_quote("moved to clementi", "claude-desktop"))
        self.assertTrue(book.hears_from("claude-code"))
        self.assertFalse(book.hears_from("claude-desktop"))


class InboxTests(CliTestBase):
    def test_add_list_get_and_remove(self):
        inbox = Inbox(self.paths)
        pid = inbox.add(proposed_by="claude-code", text="我对青霉素过敏",
                        evidence="我对青霉素过敏", reason="not_explicit")
        self.assertEqual(inbox.add(proposed_by="claude-code", text="我对青霉素过敏",
                                   evidence="x", reason="not_explicit"), pid)   # no duplicate
        (p,) = inbox.list()
        self.assertEqual((p.text, p.proposed_by, p.reason), ("我对青霉素过敏", "claude-code",
                                                            "not_explicit"))
        self.assertEqual(inbox.get(pid[:8]).id, pid)
        self.assertIsNone(inbox.get(pid[:3]))                       # too short a prefix
        self.assertTrue(inbox.remove(pid))
        self.assertEqual(inbox.count(), 0)
        self.assertTrue(os.path.dirname(inbox_path(self.paths)) == self.paths.home)

    def test_a_proposer_cannot_flood_the_inbox(self):
        inbox = Inbox(self.paths)
        for n in range(MAX_PENDING_PER_PROPOSER):
            inbox.add(proposed_by="reviewer", text=f"fact {n}", evidence="e", reason="reviewer")
        with self.assertRaises(InboxFull):
            inbox.add(proposed_by="reviewer", text="one more", evidence="e", reason="reviewer")
        inbox.add(proposed_by="claude-code", text="another proposer", evidence="e",
                  reason="not_explicit")

    def test_removed_text_leaves_the_file(self):
        inbox = Inbox(self.paths)
        pid = inbox.add(proposed_by="claude-code", text="SYNTHETIC-CANARY-TEXT",
                        evidence="SYNTHETIC-CANARY-EVIDENCE", reason="not_explicit")
        inbox.remove(pid)
        with open(inbox_path(self.paths), "rb") as fh:
            raw = fh.read()
        self.assertNotIn(b"SYNTHETIC-CANARY", raw)


if __name__ == "__main__":
    unittest.main()
