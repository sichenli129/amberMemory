"""The Librarian with a stand-in model: it only suggests; its suggestions are
checked; additions go to the inbox; it sees no other app's private memories."""

import json
import os
import unittest

from amber_memory.ui.librarian import context as memory_context
from amber_memory.ui.librarian.service import Librarian, read_text_file
from amber_memory.writer.inbox import Inbox
from memory_system import MemoryStore
from tests.uikit import UiTestBase


class FakeModel:
    def __init__(self, *answers):
        self.answers, self.calls = list(answers), []

    def __call__(self, system, stdin, framed=False):
        self.calls.append((system, stdin, framed))
        answer = self.answers.pop(0)
        return answer if isinstance(answer, str) else json.dumps(answer, ensure_ascii=False)


class LibrarianTests(UiTestBase):
    def setUp(self):
        super().setUp()
        self.cat = self.add("Owner has a cat named Mochi.")
        self.flat = self.add("Owner lives in Shanghai.")
        self.private = self.add("Owner's secret project codename is Lark.", None, "claude-code")

    def librarian(self, *answers):
        self.model = FakeModel(*answers)
        return Librarian(self.paths, extractor=self.model)

    def names(self):
        with MemoryStore(self.paths.database) as store:
            return memory_context.build(store, "")

    def test_the_context_names_memories_and_hides_other_apps_private_ones(self):
        context = self.names()
        self.assertEqual(set(context.ids.values()), {self.cat, self.flat})
        self.assertNotIn("Lark", context.block())
        self.assertTrue(context.block().startswith("[m1]"))

    def test_add_and_replace_become_inbox_proposals_with_the_owners_words(self):
        context = self.names()
        flat_name = next(n for n, i in context.ids.items() if i == self.flat)
        lib = self.librarian({"reply": "Updated.", "actions": [
            {"kind": "replace", "memory": flat_name, "text": "Owner lives in Clementi."},
            {"kind": "add", "text": "Owner studies at NTU.", "event_date": None}]})
        answer = lib.chat("I moved to Clementi and I study at NTU now")
        self.assertEqual(answer["reply"], "Updated.")
        proposals = {p.text: p for p in Inbox(self.paths).list()}
        self.assertEqual(proposals["Owner lives in Clementi."].replaces_id, self.flat)
        self.assertEqual(proposals["Owner studies at NTU."].proposed_by, "librarian")
        self.assertIn("Clementi", proposals["Owner studies at NTU."].evidence)
        self.assertEqual(len(self.call("list_memories")), 3)          # nothing written
        system, stdin, framed = self.model.calls[0]
        self.assertTrue(framed)
        self.assertLess(stdin.index("MEMORIES>>>"), stdin.index("YOUR TASK"))
        self.assertIn("I moved to Clementi", stdin)

    def test_deletions_are_cards_and_nothing_is_deleted(self):
        context = self.names()
        cat_name = next(n for n, i in context.ids.items() if i == self.cat)
        lib = self.librarian({"reply": "ok", "actions": [
            {"kind": "delete", "memory": cat_name, "why": "duplicate"}]})
        card = lib.chat("delete the cat one")["actions"][0]
        self.assertEqual(card["memory_id"], self.cat)
        self.assertEqual(len(self.call("list_memories")), 3)

    def test_bad_suggestions_are_dropped(self):
        lib = self.librarian({"reply": "x", "actions": [
            {"kind": "delete", "memory": "m99"},
            {"kind": "replace", "memory": self.cat, "text": "real ids are not names"},
            {"kind": "add", "text": "My password is hunter22"},
            {"kind": "add", "text": "Owner has a cat named Mochi."},
            {"kind": "erase", "memory": "m1"},
            {"kind": "add", "text": "x" * 600},
            "not a dict"]})
        answer = lib.chat("tidy up")
        self.assertEqual(answer["actions"], [])
        self.assertEqual(Inbox(self.paths).count(), 0)

    def test_an_unreadable_answer_is_a_plain_error_and_history_stays_short(self):
        lib = self.librarian("I cannot answer in JSON, sorry")
        with self.assertRaisesRegex(Exception, "could not be read"):
            lib.chat("hello")
        lib = self.librarian(*[{"reply": str(i), "actions": []} for i in range(15)])
        for i in range(15):
            lib.chat(f"message {i}")
        self.assertLessEqual(len(lib._history), 20)
        self.assertIn("message 13", self.model.calls[-1][1])

    def test_import_keeps_only_quoted_facts(self):
        text = "日记\n今天我开始学日语了，每周两次。\n我妈妈的生日是五月三日。\n"
        lib = self.librarian({"memories": [
            {"text": "我在学日语，每周两次", "quote": "我开始学日语了，每周两次"},
            {"text": "我会弹钢琴", "quote": "我每天弹钢琴"},
            {"text": "Owner lives in Shanghai.", "quote": "今天我开始学日语了"}]})
        result = lib.import_text(text, "diary.txt")
        self.assertEqual((result["proposals"], result["dropped"]), (1, 2))
        proposal = Inbox(self.paths).list()[0]
        self.assertEqual(proposal.reason, "import")
        self.assertEqual(proposal.evidence, "我开始学日语了，每周两次")
        self.assertIn("FILE>>>", self.model.calls[0][1])

    def test_import_limits_and_encodings(self):
        lib = self.librarian()
        with self.assertRaisesRegex(Exception, "too long"):
            lib.import_text("x" * 200_000, "big.txt")
        path = os.path.join(self.tmp.name, "gbk.txt")
        with open(path, "wb") as fh:
            fh.write("我喜欢下雨天".encode("gb18030"))
        self.assertEqual(read_text_file(path), "我喜欢下雨天")

    def test_import_through_the_bridge_uses_the_owners_file_choice(self):
        path = os.path.join(self.tmp.name, "notes.txt")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write("I started running every Sunday.")
        self.backend._librarian_obj = self.librarian({"memories": [
            {"text": "Owner runs every Sunday.", "quote": "running every Sunday"}]})
        self.backend._pick_file = lambda: path
        self.assertEqual(self.call("librarian_import")["proposals"], 1)
        self.backend._pick_file = lambda: None
        self.assertEqual(self.call("librarian_import"), {"cancelled": True})
        self.backend._pick_file = lambda: os.path.join(self.tmp.name, "x.exe")
        self.assertIn(".txt", self.fails("librarian_import"))


if __name__ == "__main__":
    unittest.main()
