"""usage_log: one line per tool call, outcome read from the real tool answers,
no text kept, monthly files, fail-soft. Synthetic memories, temporary runtime folder."""

import os
import time
import unittest
import unittest.mock

from amber_memory import usage_log
from amber_memory.server.sessions import SessionBook
from amber_memory.server.write_service import WriteService
from tests.serverkit import ServerTestBase

AGENT = "claude-desktop"


class ClassifyRealAnswersTests(ServerTestBase):
    """The outcome comes from the services' own answers, so these use them."""

    def test_recall_hit_none_and_invalid(self):
        service = self.service()
        hit = usage_log.classify(service.tool_recall(AGENT, "morning coffee"))
        self.assertEqual((hit["outcome"], hit["count"], hit["ids"]), ("hit", 1, [self.shared]))
        self.assertEqual(usage_log.classify(service.tool_recall(AGENT, "Penang trip plan"))
                         ["outcome"], "none")
        self.assertEqual(usage_log.classify(service.tool_recall(AGENT, " "))["outcome"],
                         "invalid")

    def test_timeline_none_and_invalid(self):
        service = self.service()
        self.assertEqual(usage_log.classify(
            service.tool_timeline(AGENT, "2020-01-01", "2020-01-08"))["outcome"], "none")
        self.assertEqual(usage_log.classify(
            service.tool_timeline(AGENT, "last week", "now"))["outcome"], "invalid")

    def test_write_outcomes(self):
        sessions = SessionBook()
        writes = WriteService(self.ready(self.worker()), sessions)
        inbox = usage_log.classify(writes.remember(AGENT, "我对花生过敏", "我对花生过敏"))
        self.assertEqual(inbox["outcome"], "inbox")
        self.assertEqual(len(inbox["ids"]), 1)               # the proposal's short id
        self.assertEqual(usage_log.classify(writes.remember(AGENT, "x", ""))["outcome"],
                         "refused")
        sessions.record_message("s1", "记住：我每天早上喝拿铁咖啡", agent="claude-code")
        saved = usage_log.classify(writes.remember("claude-code", "我每天早上喝拿铁咖啡",
                                                   "我每天早上喝拿铁咖啡"))
        self.assertEqual(saved["outcome"], "saved")
        self.assertEqual(usage_log.classify(writes.forget(AGENT, self.shared))["outcome"],
                         "requested")
        self.assertEqual(usage_log.classify(writes.my_requests(AGENT))["outcome"], "listed")
        self.assertEqual(usage_log.classify(writes.forget(AGENT, "nope"))["outcome"], "error")

    def test_unknown_answers_are_other(self):
        self.assertEqual(usage_log.classify("something new")["outcome"], "other")
        self.assertEqual(usage_log.classify(None)["outcome"], "other")


class RecordTests(ServerTestBase):
    def test_a_line_holds_no_text_and_lands_in_this_months_file(self):
        answer = self.service().tool_recall(AGENT, "morning coffee")
        usage_log.record(self.paths, AGENT, "recall", answer, time.perf_counter())
        files = os.listdir(usage_log.usage_dir(self.paths))
        self.assertEqual(len(files), 1)
        month = files[0][len("usage_"):-len(".jsonl")]
        [entry] = usage_log.read_month(self.paths, month)
        self.assertEqual((entry["agent"], entry["tool"], entry["outcome"], entry["count"]),
                         (AGENT, "recall", "hit", 1))
        with open(os.path.join(usage_log.usage_dir(self.paths), files[0]),
                  encoding="utf-8") as fh:
            raw = fh.read()
        self.assertNotIn("latte", raw)
        self.assertNotIn("coffee", raw)

    def test_target_is_kept_for_id_tools(self):
        usage_log.record(self.paths, AGENT, "forget", "NOT done: x", time.perf_counter(),
                         target=self.shared)
        month = os.listdir(usage_log.usage_dir(self.paths))[0][6:13]
        self.assertEqual(usage_log.read_month(self.paths, month)[0]["target"], self.shared)

    def test_a_log_failure_never_raises(self):
        with unittest.mock.patch("builtins.open", side_effect=OSError("disk full")):
            usage_log.record(self.paths, AGENT, "recall", "No stored memory", 0.0)
        with unittest.mock.patch.object(usage_log, "owner_now", side_effect=ValueError):
            usage_log.record(self.paths, AGENT, "recall", "No stored memory", 0.0)

    def test_read_month_rejects_bad_names_and_skips_bad_lines(self):
        self.assertEqual(usage_log.read_month(self.paths, "../x"), [])
        os.makedirs(usage_log.usage_dir(self.paths), exist_ok=True)
        with open(os.path.join(usage_log.usage_dir(self.paths), "usage_2026-01.jsonl"),
                  "w", encoding="utf-8") as fh:
            fh.write('{"tool":"recall"}\nnot json\n[1]\n')
        self.assertEqual(usage_log.read_month(self.paths, "2026-01"), [{"tool": "recall"}])


if __name__ == "__main__":
    unittest.main()
