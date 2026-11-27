"""Control UI: overview, settings, recall log, backups."""

import socket
import unittest

from amber_memory import recall_log, settings
from tests.uikit import UiTestBase


class UiStatusTests(UiTestBase):
    def setUp(self):
        super().setUp()
        with socket.socket() as s:                      # a port nothing listens on
            s.bind(("127.0.0.1", 0))
            settings.set_server_port(self.paths, s.getsockname()[1])

    def test_status_counts_and_settings(self):
        self.add("Owner likes rain.")
        status = self.call("status")
        self.assertEqual(status["database_state"], "healthy")
        self.assertEqual(status["memories_current"], 1)
        self.assertFalse(status["server_running"])
        self.assertEqual(status["auto_recall"], settings.stored_auto_recall(self.paths))

    def test_settings_change_like_the_console(self):
        self.call("set_setting", "enabled", True)
        self.assertEqual(self.call("set_setting", "auto_recall", "shadow")["auto_recall"],
                         "shadow")
        self.assertTrue(self.call("set_setting", "reviewer", True)["reviewer_effective"])
        self.assertEqual(self.call("set_setting", "reviewer_model",
                                   "claude-cli:sonnet")["reviewer_model"], "claude-cli:sonnet")
        self.assertEqual(self.call("set_setting", "timezone", "+08:00")["timezone"], "+08:00")
        off = self.call("set_setting", "project_off_add", self.tmp.name)["project_off"]
        self.assertEqual(len(off), 1)
        self.assertEqual(self.call("set_setting", "project_off_remove",
                                   self.tmp.name)["project_off"], [])

    def test_bad_settings_are_refused(self):
        self.assertIn("off, shadow or on", self.fails("set_setting", "auto_recall", "loud"))
        self.assertIn("claude-cli", self.fails("set_setting", "reviewer_model", "gpt; rm"))
        self.assertIn("on or off", self.fails("set_setting", "enabled", "yes"))
        self.assertIn("Unknown setting", self.fails("set_setting", "server_port", 80))

    def test_recall_log_shows_text_from_the_database(self):
        memory_id = self.add("The owner's cat is Mochi.")
        recall_log.append(self.paths, {"at": "2026-11-27T10:00:00", "agent": "claude-code",
                                       "mode": "on", "outcome": "injected", "tokens": 9,
                                       "memories": [{"id": memory_id, "why": "meaning"}]})
        rows = self.call("recall_log")
        self.assertEqual(rows[0]["memories"][0]["text"], "The owner's cat is Mochi.")

    def test_backup_now_and_list(self):
        made = self.call("backup_now")["file"]
        self.assertEqual(self.call("list_backups")[0]["file"], made)
        self.assertEqual(self.call("server_log"), [])


if __name__ == "__main__":
    unittest.main()
