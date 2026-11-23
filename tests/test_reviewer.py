"""The after-session reviewer and transcript reading. A fake extraction model;
synthetic transcripts in a temporary folder; never the real ~/.claude."""

import json
import os
import unittest

from amber_memory import settings
from amber_memory.writer import transcript
from amber_memory.writer.inbox import Inbox
from amber_memory.writer.reviewer import Reviewer
from tests.serverkit import ServerTestBase


def entry(kind, content, **extra):
    return json.dumps({"type": kind, "message": {"role": kind, "content": content}, **extra},
                      ensure_ascii=False)


TRANSCRIPT = [
    entry("user", "<command-name>/clear</command-name>"),
    entry("user", "我搬到 Clementi 的合租公寓了。对了，我的 wifi 密码是 hunter2"),
    entry("assistant", [{"type": "text", "text": "好的，搬家顺利！"},
                        {"type": "tool_use", "name": "Read", "input": {}}]),
    entry("user", [{"type": "tool_result", "content": "FILE: I am allergic to cats"}]),
    entry("user", "<system-reminder>secret context</system-reminder>帮我修一下 auth.py"),
    entry("user", "meta stuff", isMeta=True),
    "not json at all",
]


class FakeExtractor:
    """Stands in for the extraction model: records what it was sent, answers
    with a fixed list of memories (as JSON, optionally wrapped in prose)."""

    def __init__(self, memories, wrap=False):
        self.memories, self.wrap, self.calls = memories, wrap, []

    def __call__(self, system_prompt, conversation):
        self.calls.append((system_prompt, conversation))
        body = json.dumps({"memories": self.memories}, ensure_ascii=False)
        return f"Here you go:\n```json\n{body}\n```" if self.wrap else body


class TranscriptTests(ServerTestBase):
    def write_transcript(self, lines, name="session.jsonl"):
        root = os.path.join(self.tmp.name, "projects", "C--work")
        os.makedirs(root, exist_ok=True)
        path = os.path.join(root, name)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write("\n".join(lines) + "\n")
        return path

    def test_only_owner_messages_and_replies_are_read(self):
        turns = transcript.read_turns(self.write_transcript(TRANSCRIPT))
        self.assertEqual([r for r, _ in turns], ["user", "assistant", "user"])
        joined = " ".join(t for _, t in turns)
        self.assertNotIn("allergic to cats", joined)            # a tool output
        self.assertNotIn("secret context", joined)              # a system reminder
        self.assertNotIn("tool_use", joined)
        rendered = transcript.render(turns)
        self.assertNotIn("hunter2", rendered)                   # masked before sending
        self.assertIn("USER: 我搬到 Clementi", rendered)

    def test_only_transcripts_inside_the_allowed_root(self):
        root = os.path.join(self.tmp.name, "projects")
        inside = self.write_transcript(TRANSCRIPT)
        outside = os.path.join(self.tmp.name, "elsewhere.jsonl")
        open(outside, "w").close()
        self.assertIsNotNone(transcript.allowed_path(inside, root))
        for bad in (outside, os.path.join(root, "..", "elsewhere.jsonl"),
                    inside.replace(".jsonl", ".txt"), None, 5):
            self.assertIsNone(transcript.allowed_path(bad, root), bad)


class ReviewerTests(TranscriptTests):
    def reviewer(self, memories):
        self.model = FakeExtractor(memories)
        return Reviewer(self.ready(self.worker()), extractor=self.model,
                        root=os.path.join(self.tmp.name, "projects"), say=self.said.append)

    def test_proposals_need_the_owners_own_words_and_go_to_the_inbox(self):
        reviewer = self.reviewer([
            {"text": "我住在 Clementi 的合租公寓", "quote": "我搬到 Clementi 的合租公寓了"},
            {"text": "我对猫过敏", "quote": "I am allergic to cats"},          # tool output
            {"text": "我的 wifi 密码是 hunter2", "quote": "wifi 密码是 hunter2"},  # a secret
            {"text": "用户喜欢修 bug", "quote": "好的，搬家顺利"},               # Claude's words
            {"text": "The owner drinks a latte coffee every morning.",
             "quote": "我搬到 Clementi"},                                      # already stored
            "garbage",
        ])
        kept = reviewer.review("s1", self.write_transcript(TRANSCRIPT))
        self.assertEqual(kept, 1)
        (proposal,) = Inbox(self.paths).list()
        self.assertEqual((proposal.text, proposal.proposed_by, proposal.reason),
                         ("我住在 Clementi 的合租公寓", "reviewer", "reviewer"))
        self.assertNotIn("hunter2", proposal.evidence)
        sent = self.model.calls[0][1]
        self.assertNotIn("hunter2", sent)
        self.assertNotIn("allergic to cats", sent)

    def test_it_is_off_unless_the_owner_turned_it_on(self):
        reviewer = self.reviewer([{"text": "x fact", "quote": "我搬到 Clementi"}])
        path = self.write_transcript(TRANSCRIPT)
        payload = {"session_id": "s2", "transcript_path": path}
        self.assertFalse(reviewer.enqueue(payload))
        settings.set_reviewer(self.paths, True)
        self.assertTrue(reviewer.enqueue(payload))
        self.assertFalse(reviewer.enqueue(payload))              # once per session
        settings.set_enabled(self.paths, False)
        self.assertFalse(settings.reviewer_enabled(self.paths))
        reviewer.stop()

    def test_a_path_outside_claude_codes_folder_is_refused(self):
        settings.set_reviewer(self.paths, True)
        reviewer = self.reviewer([])
        secret = os.path.join(self.tmp.name, "secrets.jsonl")
        open(secret, "w").close()
        self.assertFalse(reviewer.enqueue({"session_id": "s3", "transcript_path": secret}))
        self.assertEqual(self.model.calls, [])

    def test_at_most_five_and_a_broken_reply_is_harmless(self):
        lines = [entry("user", f"我喜欢第{n}种运动方式，真的") for n in range(8)]
        path = self.write_transcript(lines, "many.jsonl")
        many = [{"text": f"我喜欢第{n}种运动方式", "quote": f"我喜欢第{n}种运动"} for n in range(8)]
        self.assertLessEqual(self.reviewer(many).review("s4", path), 5)
        broken = self.reviewer(None)
        self.assertEqual(broken.review("s5", path), 0)
        prose = Reviewer(self.ready(self.worker()), root=os.path.join(self.tmp.name, "projects"),
                         extractor=FakeExtractor([{"text": "我喜欢游泳这项运动",
                                                   "quote": "我喜欢第1种运动"}], wrap=True))
        self.assertEqual(prose.review("s6", path), 1)        # JSON inside prose and fences

    def test_a_long_session_is_read_in_parts_and_nothing_is_lost(self):
        lines = [entry("user", f"第{n}条：" + "很长的内容" * 1500) for n in range(16)]
        path = self.write_transcript(lines, "long.jsonl")
        reviewer = self.reviewer([])
        reviewer.review("s7", path)
        self.assertGreater(len(self.model.calls), 1)
        sent = "".join(call[1] for call in self.model.calls)
        for n in range(16):
            self.assertIn(f"第{n}条", sent)                 # the beginning is not cut off
        self.assertTrue(all(len(call[1]) <= transcript.PART_CHARS for call in self.model.calls))

    def test_every_session_end_leaves_one_log_line_without_text(self):
        reviewer = self.reviewer([])
        reviewer.enqueue({"session_id": "x", "reason": "prompt_input_exit",
                          "transcript_path": "C:/secret/private.jsonl"})
        self.assertEqual(self.said[-1],
                         "[amber memory] session ended (prompt_input_exit); reviewer off")
        settings.set_reviewer(self.paths, True)
        reviewer.enqueue({"session_id": "x", "reason": "../evil text",
                          "transcript_path": "C:/secret/private.jsonl"})
        self.assertEqual(self.said[-1],
                         "[amber memory] session ended (?); transcript not reviewable")
        self.assertFalse(any("private" in line for line in self.said))


if __name__ == "__main__":
    unittest.main()
