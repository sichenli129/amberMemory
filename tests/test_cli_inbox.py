"""The owner's inbox and reviewer commands. Temporary runtime folder, synthetic text."""

import unittest
import uuid

from amber_memory import settings
from amber_memory.identity import cli_owner_actor
from amber_memory.writer.inbox import Inbox
from memory_system import MemoryStore
from tests.clikit import CliTestBase


class InboxCliTests(CliTestBase):
    def setUp(self):
        super().setUp()
        self.run_cli("init")
        self.inbox = Inbox(self.paths)

    def propose(self, text="我对花生过敏", **extra):
        return self.inbox.add(proposed_by="claude-code", text=text, reason="not_explicit",
                              evidence="我对花生过敏，吃了会起疹子", **extra)

    def memories(self):
        with MemoryStore(self.paths.database) as store:
            return {m.text: m for m in store.list_memories()}

    def test_the_inbox_lists_proposals_with_the_owners_words(self):
        code, out = self.run_cli("inbox", human=False)
        self.assertIn("empty", out)
        pid = self.propose()
        code, out = self.run_cli("inbox", human=False)
        self.assertIn(pid[:8], out)
        self.assertIn("我对花生过敏", out)
        self.assertIn("起疹子", out)

    def test_approving_needs_the_console_and_writes_with_evidence(self):
        pid = self.propose()
        code, out = self.run_cli("approve-proposal", pid[:8], human=False)
        self.assertEqual(code, 1)
        self.assertEqual(self.memories(), {})
        code, out = self.run_cli("approve-proposal", pid[:8])
        self.assertEqual(code, 0, out)
        memory = self.memories()["我对花生过敏"]
        with MemoryStore(self.paths.database) as store:
            (bridge,) = store.list_memory_sources(memory.id)
            self.assertIn("起疹子", store.get_source(bridge.source_id).content)
        self.assertEqual(memory.metadata()["written_by"], "claude-code")
        self.assertEqual(self.inbox.count(), 0)

    def test_approving_a_replacement_keeps_the_old_version(self):
        with MemoryStore(self.paths.database) as store:
            src = store.create_source(cli_owner_actor(), str(uuid.uuid4()),
                                      source_type="manual_import", speaker_role="user",
                                      content="old", channel="cli").outcome_ids("source")[0]
            old = store.create_memory(
                cli_owner_actor(), str(uuid.uuid4()), text="我住在宿舍", memory_type="semantic",
                subject_type="user", subject_id="owner", attributed_to="user",
                scope_type="shared", content_mode="factual", epistemic_status="asserted",
                event_status="not_applicable", evidence=[(src, "primary")]).outcome_ids("memory")[0]
        pid = self.propose("我住在 Clementi", replaces_id=old)
        code, out = self.run_cli("approve-proposal", pid[:8])
        self.assertEqual(code, 0, out)
        self.assertEqual(set(self.memories()), {"我住在 Clementi"})       # old one is past
        with MemoryStore(self.paths.database) as store:
            self.assertIsNotNone(store.get_memory(old, include_hidden=True))

    def test_rejecting_removes_it(self):
        pid = self.propose()
        code, out = self.run_cli("reject-proposal", pid[:8], human=False)
        self.assertEqual(code, 1)
        code, out = self.run_cli("reject-proposal", pid[:8])
        self.assertEqual(code, 0)
        self.assertEqual(self.inbox.count(), 0)
        code, out = self.run_cli("reject-proposal", "nonexistent")
        self.assertEqual(code, 1)

    def test_reviewer_on_needs_the_console_off_does_not(self):
        settings.set_enabled(self.paths, True)
        code, out = self.run_cli("reviewer", "on", human=False)
        self.assertEqual(code, 1)
        self.assertFalse(settings.reviewer_enabled(self.paths))
        code, out = self.run_cli("reviewer", "on")
        self.assertEqual(code, 0)
        self.assertTrue(settings.reviewer_enabled(self.paths))
        self.assertIn("sent to claude-cli", out)
        code, out = self.run_cli("reviewer", "off", human=False)
        self.assertEqual(code, 0)
        self.assertFalse(settings.reviewer_enabled(self.paths))


class ReviewerModelAndLogTests(CliTestBase):
    def test_reviewer_model_is_gated_and_validated(self):
        self.run_cli("init")
        self.assertEqual(settings.extraction_model(self.paths), "claude-cli")
        code, out = self.run_cli("reviewer-model", "deepseek-v4-pro", human=False)
        self.assertEqual(code, 1)
        code, out = self.run_cli("reviewer-model", "deepseek-v4-pro")
        self.assertEqual(code, 0)
        self.assertIn("DeepSeek", out)
        self.assertEqual(settings.extraction_model(self.paths), "deepseek-v4-pro")
        for bad in ("gpt-5", "claude-cli:", "claude-cli:x; rm"):
            code, out = self.run_cli("reviewer-model", bad)
            self.assertEqual(code, 1, bad)
        code, out = self.run_cli("reviewer-model", "claude-cli:sonnet")
        self.assertIn("Anthropic", out)

    def test_server_log_shows_the_end_of_the_log_safely(self):
        import os
        code, out = self.run_cli("server-log", human=False)
        self.assertIn("No server log", out)
        os.makedirs(self.paths.logs)
        with open(os.path.join(self.paths.logs, "server.log"), "w", encoding="utf-8") as fh:
            fh.write("first\n" + "".join(f"line {n}\n" for n in range(10))
                     + "bad \x1b[2J\n")
        code, out = self.run_cli("server-log", "--lines", "3", human=False)
        self.assertEqual(code, 0)
        self.assertNotIn("first", out)
        self.assertIn("line 9", out)
        self.assertNotIn("\x1b", out)


if __name__ == "__main__":
    unittest.main()
