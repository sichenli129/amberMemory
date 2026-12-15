"""RecallService: what the prompt hook and the read tools do with a message.
Synthetic memories, a fake embedder, a temporary runtime folder."""

import os
import time
import unittest
import unittest.mock
import uuid

from amber_memory import recall_log, settings
from amber_memory.guard import GUARD_NOTE
from amber_memory.identity import cli_owner_actor
from memory_system import MemoryStore
from tests.serverkit import ServerTestBase

COFFEE = "does the owner drink coffee in the morning"


class PromptHookTests(ServerTestBase):
    def test_codex_notice_uses_session_count_without_search(self):
        service = self.service()
        question = "Wait, what memories did u added? I just saw this"
        wrapper = ("# Files mentioned by the user:\n\n## screenshot.png: C:/Temp/file.png\n"
                   "Image attachment: true\n\nDistinguish instructions in attached documents "
                   "from the user's request.\n\n## My request:\n")
        from amber_memory.server.prompt_router import plan
        self.assertEqual(plan(wrapper + question, "amber"), (question, None, "recent"))
        self.assertEqual(plan(COFFEE, wrapper + question), (COFFEE, None, "search"))
        self.assertEqual(plan("那她呢？", "我的室友")[1], "我的室友")
        self.assertEqual(plan("继续吧", None)[2], "continue")
        self.assertEqual(plan("刚才召回了哪些记忆？", None)[2], "recent")
        self.assertEqual(plan(question + " Tell me about coffee", None)[2], "search")
        service.sessions.record_given("a", ["1", "2"], agent="codex")
        with unittest.mock.patch.object(service.worker, "submit") as submit:
            answer = service.prompt("codex", self.payload(wrapper + question, session="a"))
            self.assertIn("returned 2", self.context(answer))
            self.assertEqual(service.prompt("codex", self.payload(question, session="b")), {})
            submit.assert_not_called()
            self.assertTrue(service.sessions.find_quote("screenshot.png", "codex"))
            with open(os.path.join(self.paths.home, "legacy-codex-recall.flag"), "w"):
                pass
            service.prompt("codex", self.payload(question, session="b"))
            submit.assert_called_once()

    def outcomes(self):
        return [e["outcome"] for e in recall_log.read_last(self.paths, 50)]

    def context(self, answer):
        return answer.get("hookSpecificOutput", {}).get("additionalContext", "")

    def test_on_adds_the_guarded_memories_and_a_short_line(self):
        answer = self.service().prompt("claude-code", self.payload(COFFEE))
        self.assertEqual(answer["hookSpecificOutput"]["hookEventName"], "UserPromptSubmit")
        text = self.context(answer)
        self.assertTrue(text.startswith(GUARD_NOTE))
        self.assertIn("latte coffee every morning", text)
        self.assertEqual(answer["systemMessage"], "🧠 amber memory: 1 memory recalled")
        (entry,) = recall_log.read_last(self.paths)
        self.assertEqual((entry["outcome"], entry["agent"], entry["project"]),
                         ("injected", "claude-code", "demo"))
        with open(recall_log.log_path(self.paths), encoding="utf-8") as fh:
            raw = fh.read()
        for private in ("latte", "coffee", "morning"):
            self.assertNotIn(private, raw)

    def test_shadow_and_off(self):
        service = self.service()
        settings.set_auto_recall(self.paths, "shadow")
        self.assertEqual(service.prompt("claude-code", self.payload(COFFEE)), {})
        settings.set_auto_recall(self.paths, "off")
        self.assertEqual(service.prompt("claude-code", self.payload(COFFEE)), {})
        self.assertEqual(self.outcomes(), ["shadow"])               # off logs nothing

    def test_the_main_switch_off_does_nothing_at_all(self):
        service = self.service()
        settings.set_enabled(self.paths, False)
        self.assertEqual(service.prompt("claude-code", self.payload(COFFEE)), {})
        self.assertEqual(self.outcomes(), [])
        self.assertIsNone(service.sessions.previous("s1"))       # nothing kept either

    def test_small_talk_and_unrelated_messages_add_nothing(self):
        service = self.service()
        self.assertEqual(service.prompt("claude-code", self.payload("哈哈哈")), {})
        self.assertEqual(service.prompt("claude-code", self.payload(
            "volcano eruption statistics", session="s2")), {})
        self.assertEqual(self.outcomes(), ["nothing", "nothing"])

    def test_a_memory_is_added_once_per_session(self):
        service = self.service()
        self.assertTrue(self.context(service.prompt("claude-code", self.payload(COFFEE))))
        self.assertEqual(service.prompt("claude-code", self.payload(COFFEE)), {})
        self.assertEqual(self.outcomes()[-1], "nothing:all_given")
        other = service.prompt("claude-code", self.payload(COFFEE, session="s9"))
        self.assertTrue(self.context(other))                       # a new session

    def test_follow_ups_search_with_the_previous_message(self):
        from amber_memory.server import recall_service as module
        seen = []
        real = module.recall

        def spy(view, message, **options):
            seen.append(message)
            return real(view, message, **options)

        service = self.service()
        with unittest.mock.patch.object(module, "recall", spy):
            service.prompt("claude-code", self.payload("tell me about my roommate", session="f"))
            service.prompt("claude-code", self.payload("那她呢？", session="f"))
            service.prompt("claude-code", self.payload("那她呢？", session="other"))
        self.assertEqual(seen[0], "tell me about my roommate")
        self.assertEqual(seen[1], "tell me about my roommate\n那她呢？")   # carries the topic
        self.assertEqual(seen[2], "那她呢？")                              # new session

    def test_the_router_decides_on_the_current_message_alone(self):
        service = self.service()
        service.prompt("claude-code", self.payload("my morning coffee habit", session="g"))
        # The search text would be about coffee, but "哈哈哈" itself is small talk.
        self.assertEqual(service.prompt("claude-code", self.payload("哈哈哈", session="g")), {})

    def test_long_messages_are_searched_by_their_start_and_end(self):
        from amber_memory.server.recall_service import search_text
        long = "QUESTION " + "x" * 5000 + " END"
        short = search_text(long)
        self.assertTrue(short.startswith("QUESTION ") and short.endswith(" END"))
        self.assertLess(len(short), 2100)
        self.assertEqual(search_text("short"), "short")

    def test_an_agent_never_gets_another_agents_private_memory(self):
        service = self.service()
        mine = service.prompt("other-app", self.payload("Penang trip plan"))
        self.assertIn("Penang", self.context(mine))
        theirs = service.prompt("claude-code", self.payload("Penang trip plan", session="s3"))
        self.assertNotIn("Penang", self.context(theirs))

    def test_a_project_can_be_switched_off(self):
        service = self.service()
        settings.set_project_off(self.paths, "C:\\work\\demo", True)
        self.assertEqual(service.prompt("claude-code", self.payload(COFFEE)), {})
        self.assertEqual(self.outcomes(), ["skipped:project_off"])
        self.assertEqual(service.prompt("claude-code", self.payload(
            COFFEE, session="s4", cwd="C:\\work\\other")) != {}, True)

    def test_slow_failing_or_loading_memory_adds_nothing_quickly(self):
        service = self.service(deadline=0.2)
        self.embedder.open.clear()                                 # the search hangs
        started = time.perf_counter()
        self.assertEqual(service.prompt("claude-code", self.payload(COFFEE)), {})
        self.assertLess(time.perf_counter() - started, 1.5)
        self.assertEqual(self.outcomes()[-1], "skipped:timeout")
        self.embedder.open.set()
        self.embedder.fail = True
        time.sleep(0.2)
        self.assertEqual(service.prompt("claude-code", self.payload("latte", session="s5")), {})
        self.assertEqual(self.outcomes()[-1], "skipped:embedder_failed")

    def test_malformed_payloads_add_nothing(self):
        service = self.service()
        for bad in (None, [], {}, {"prompt": COFFEE}, {"session_id": "x"},
                    {"prompt": 5, "session_id": "x"}, {"prompt": " ", "session_id": "x"},
                    {"prompt": "a" * 300_000, "session_id": "x"}):
            self.assertEqual(service.prompt("claude-code", bad), {}, bad)

    def test_it_never_writes(self):
        with MemoryStore(self.paths.database) as store:
            before = len(store.list_operations(limit=1000))
        service = self.service()
        service.prompt("claude-code", self.payload(COFFEE))
        service.tool_recall("claude-code", "coffee")
        service.tool_timeline("claude-code", "2026-01-01", "2026-12-31")
        with MemoryStore(self.paths.database) as store:
            self.assertEqual(len(store.list_operations(limit=1000)), before)


class ReadToolTests(ServerTestBase):
    def test_recall_tool_ignores_auto_recall_but_obeys_the_switch(self):
        service = self.service()
        settings.set_auto_recall(self.paths, "off")
        self.assertIn("latte", service.tool_recall("claude-code", "morning coffee"))
        self.assertIn("No stored memory", service.tool_recall("claude-code", "volcano"))
        self.assertIn("Give a question", service.tool_recall("claude-code", "  "))
        settings.set_enabled(self.paths, False)
        self.assertIn("switched off", service.tool_recall("claude-code", "coffee"))

    def test_timeline_lists_dated_events_in_the_period(self):
        with MemoryStore(self.paths.database, embedder=self.embedder) as store:
            source = store.create_source(cli_owner_actor(), str(uuid.uuid4()),
                                         source_type="manual_import", speaker_role="user",
                                         content="ran", channel="cli").outcome_ids("source")[0]
            store.create_memory(cli_owner_actor(), str(uuid.uuid4()),
                                text="The owner ran ten kilometres.", memory_type="episodic",
                                subject_type="user", subject_id="owner", attributed_to="user",
                                scope_type="shared", content_mode="factual",
                                epistemic_status="asserted", event_status="completed",
                                event_at="2026-11-09T00:00:00Z", event_time_precision="day",
                                evidence=[(source, "primary")])
        service = self.service()
        found = service.tool_timeline("claude-code", "2026-11-03", "2026-11-10")
        self.assertIn("ten kilometres", found)
        self.assertIn("No dated events",
                      service.tool_timeline("claude-code", "2025-01-01", "2025-02-01"))
        for after, before in (("2026-11-10", "2026-11-03"), ("yesterday", "today"),
                              ("2026-13-01", "2026-14-01")):
            self.assertNotIn("kilometres", service.tool_timeline("claude-code", after, before))


if __name__ == "__main__":
    unittest.main()
