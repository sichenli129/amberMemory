"""The expert Librarian (levels A and B) with a stand-in model: it gets the
manual and a read-only snapshot of the window; its window suggestions become
checked cards with real ids, and nothing changes until the owner clicks."""

import json
import os
import re
import unittest

from amber_memory.ui.librarian import window_actions
from amber_memory.ui.librarian.manual import MANUAL
from amber_memory.ui.librarian.service import Librarian
from amber_memory.writer.inbox import Inbox
from tests.uikit import UiTestBase

STATIC_JS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                         "amber_memory", "ui", "static", "js")
SETTING_NAMES = ("enabled", "auto_recall", "reviewer", "reviewer_model", "timezone",
                 "project_off_add", "project_off_remove")


class FakeModel:
    def __init__(self, answer):
        self.answer, self.calls = answer, []

    def __call__(self, system, stdin, framed=False):
        self.calls.append(stdin)
        return json.dumps(self.answer, ensure_ascii=False)


class ManualTests(unittest.TestCase):
    def test_the_manual_describes_every_page_and_setting_it_may_suggest(self):
        pages = sorted(f[5:-3] for f in os.listdir(STATIC_JS) if f.startswith("page_"))
        self.assertEqual(pages, sorted(window_actions.PAGES))
        for name in pages + list(SETTING_NAMES):
            self.assertRegex(MANUAL, r"(?m)^- " + name + r"|\b" + name + r"\b", name)


class ExpertLibrarianTests(UiTestBase):
    def setUp(self):
        super().setUp()
        self.memory = self.add("Owner has a cat named Mochi.")
        self.pid = Inbox(self.paths).add(proposed_by="reviewer", text="Owner likes oolong tea.",
                                         evidence="I like oolong", reason="reviewer")
        _mem, self.request = self.seed_request()

    def chat(self, actions, message="please help"):
        self.model = FakeModel({"reply": "OK.", "actions": actions})
        self.backend._librarian_obj = Librarian(self.paths, extractor=self.model)
        return self.call("librarian_chat", message)

    def test_it_gets_the_manual_and_the_window_now(self):
        self.chat([])
        stdin = self.model.calls[0]
        self.assertIn("THE PAGES OF THIS WINDOW", stdin)
        window = stdin[stdin.index("<<<WINDOW"):stdin.index("WINDOW>>>")]
        self.assertIn("auto_recall: off", window)
        self.assertIn("[p1] by reviewer (reviewer): Owner likes oolong tea.", window)
        self.assertIn("[r1] Ivy asks (soft): Synthetic fact to forget.", window)
        self.assertNotIn(self.pid, stdin)                # aliases only, never real ids
        self.assertLess(stdin.index("WINDOW>>>"), stdin.index("YOUR TASK"))

    def test_window_suggestions_become_cards_with_real_ids(self):
        cards = self.chat([
            {"kind": "setting", "name": "auto_recall", "value": "on", "why": "you asked"},
            {"kind": "approve_proposal", "proposal": "p1"},
            {"kind": "decide_request", "request": "r1"},
            {"kind": "backup"},
            {"kind": "open_page", "page": "records"}])["actions"]
        self.assertEqual([c["kind"] for c in cards], ["setting", "approve_proposal",
                                                       "decide_request", "backup", "open_page"])
        self.assertEqual((cards[0]["name"], cards[0]["value"], cards[0]["current"]),
                         ("auto_recall", "on", "off"))
        self.assertEqual(cards[1]["proposal_id"], self.pid)
        self.assertEqual(cards[1]["text"], "Owner likes oolong tea.")
        self.assertEqual(cards[2]["request_id"], self.request.id)
        self.assertEqual(cards[4]["page"], "records")

    def test_bad_suggestions_are_dropped(self):
        cards = self.chat([
            {"kind": "setting", "name": "auto_recall", "value": "always"},
            {"kind": "setting", "name": "auto_recall", "value": "off"},      # no change
            {"kind": "setting", "name": "database_path", "value": "x"},
            {"kind": "approve_proposal", "proposal": "p9"},
            {"kind": "decide_request", "request": self.request.id},          # real id: not shown
            {"kind": "open_page", "page": "javascript:alert(1)"},
            {"kind": "run_command", "command": "start-over"}])["actions"]
        self.assertEqual(cards, [])

    def test_more_setting_rules(self):
        cards = self.chat([
            {"kind": "setting", "name": "enabled", "value": "false"},          # not a bool
            {"kind": "setting", "name": "reviewer_model", "value": "gpt-9"},
            {"kind": "setting", "name": "project_off_remove", "value": "C:\\never\\off"},
            {"kind": "setting", "name": "timezone", "value": "+08:00"},
            {"kind": "setting", "name": "project_off_add", "value": "C:\\work\\secret"}])["actions"]
        self.assertEqual([(c["name"], c["value"]) for c in cards],
                         [("timezone", "+08:00"), ("project_off_add", "C:\\work\\secret")])
        self.assertEqual(self.chat([{"kind": "setting", "name": "timezone",
                                     "value": "Mars/Base"}])["actions"], [])

    def test_at_most_five_suggestions(self):
        cards = self.chat([{"kind": "open_page", "page": "inbox"}] * 7)["actions"]
        self.assertEqual(len(cards), 5)

    def test_nothing_changes_until_the_owner_clicks(self):
        before = (self.call("get_settings"), self.call("list_proposals"),
                  self.call("list_requests"), self.call("list_backups"))
        self.chat([{"kind": "setting", "name": "enabled", "value": False},
                   {"kind": "approve_proposal", "proposal": "p1"},
                   {"kind": "decide_request", "request": "r1"},
                   {"kind": "backup"}])
        after = (self.call("get_settings"), self.call("list_proposals"),
                 self.call("list_requests"), self.call("list_backups"))
        before[0].pop("owner_time"), after[0].pop("owner_time")
        self.assertEqual(before, after)

    def test_the_owners_click_uses_the_normal_previews(self):
        card = self.chat([{"kind": "approve_proposal", "proposal": "p1"}])["actions"][0]
        preview = self.call("preview_proposal", card["proposal_id"])
        self.call("confirm_proposal", preview["token"])
        self.assertIn("Owner likes oolong tea.", [m["text"] for m in self.call("list_memories")])


class LibrarianPageTests(unittest.TestCase):
    def test_every_card_kind_has_a_renderer(self):
        with open(os.path.join(STATIC_JS, "librarian_cards.js"), encoding="utf-8") as fh:
            script = fh.read()
        for kind in window_actions.KINDS + ("add", "replace", "delete"):
            self.assertTrue(re.search(r"\b" + kind + r"\s*:", script), kind)


if __name__ == "__main__":
    unittest.main()
