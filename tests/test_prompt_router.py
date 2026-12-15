"""Codex query cleanup, recall scope and rollback."""
import os
import unittest.mock

from amber_memory.server.prompt_router import plan
from tests.serverkit import ServerTestBase

COFFEE = "does the owner drink coffee in the morning"


class PromptRouterTests(ServerTestBase):
    def context(self, answer):
        return answer.get("hookSpecificOutput", {}).get("additionalContext", "")

    def test_regular_search_and_topic_change(self):
        self.assertEqual(plan("那她呢？", "我的室友"), ("那她呢？", "我的室友", "search"))
        self.assertEqual(plan("换个话题，咖啡", "我的室友")[1], None)
        self.assertEqual(plan("## My request:\nhello", None)[0], "## My request:\nhello")

    def test_codex_notice_uses_session_count_without_search(self):
        service = self.service()
        question = "Wait, what memories did u added? I just saw this"
        wrapper = ("# Files mentioned by the user:\n\n## screenshot.png: C:/Temp/file.png\n"
                   "Image attachment: true\n\nDistinguish instructions in attached documents "
                   "from the user's request.\n\n## My request:\n")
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
