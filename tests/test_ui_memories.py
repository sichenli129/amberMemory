"""Control UI: browse, search, evidence, add, correct, delete, restore."""

import shutil
import unittest

from memory_system import MemoryStore
from tests.uikit import UiTestBase


class UiMemoryTests(UiTestBase):
    def test_add_needs_a_preview_and_writes_once(self):
        preview = self.call("preview_add", "Owner keeps a  bonsai.", "2026-10-01", None)
        self.assertEqual(preview["scope"], "shared")
        self.assertEqual(self.call("list_memories"), [])
        memory_id = self.call("confirm_add", preview["token"])["id"]
        self.assertIn("expired or was already used", self.fails("confirm_add", preview["token"]))
        listed = self.call("list_memories")
        self.assertEqual([m["id"] for m in listed], [memory_id])
        self.assertEqual(listed[0]["text"], "Owner keeps a bonsai.")
        self.assertEqual(listed[0]["type"], "episodic")
        self.assertIn("already a memory", self.fails("preview_add", "Owner keeps a bonsai."))

    def test_bad_input_is_refused_before_any_preview(self):
        self.assertIn("event_date", self.fails("preview_add", "x", "yesterday", None))
        self.assertIn("not a valid agent id", self.fails("preview_add", "x", None, "two words"))
        self.assertIn("longer than", self.fails("preview_add", "x" * 600))

    def test_search_and_evidence(self):
        memory_id = self.add("The owner's sister is called Lan.")
        hits = self.call("search_memories", "sister")
        self.assertEqual(hits[0]["id"], memory_id)
        found = self.call("evidence", memory_id)
        self.assertEqual(found["evidence"][0]["content"], "The owner's sister is called Lan.")
        self.assertEqual(found["evidence"][0]["channel"], "ui")
        self.assertEqual(self.call("search_memories", "   "), [])

    def test_correct_then_soft_delete_and_restore(self):
        memory_id = self.add("Owner plays the guitr.")
        fixed = self.call("correct_memory", memory_id, "Owner plays the guitar.", 1)
        self.assertEqual(fixed["text"], "Owner plays the guitar.")
        self.assertIn("changed since", self.fails("correct_memory", memory_id, "Owner plays the piano.", 1))
        preview = self.call("preview_delete", memory_id, "soft_delete")
        self.call("confirm_delete", preview["token"])
        self.assertEqual(self.call("list_memories"), [])
        hidden = self.call("list_memories", True)
        self.assertTrue(hidden[0]["deleted"])
        self.call("restore_memory", memory_id, hidden[0]["version"])
        self.assertEqual(len(self.call("list_memories")), 1)

    def test_hard_delete_preview_names_it_permanent(self):
        memory_id = self.add("Owner's throwaway note.")
        preview = self.call("preview_delete", memory_id, "hard_delete")
        self.assertTrue(any("PERMANENT" in note for note in preview["notes"]))
        self.call("confirm_delete", preview["token"])
        with MemoryStore(self.paths.database) as store:
            self.assertEqual(store.list_memories(include_deleted=True), ())
        self.assertIn("Unknown delete action", self.fails("preview_delete", memory_id, "erase"))

    def test_no_database_gives_a_plain_message(self):
        shutil.rmtree(self.paths.home)
        self.assertIn("not ready", self.fails("list_memories"))


if __name__ == "__main__":
    unittest.main()
