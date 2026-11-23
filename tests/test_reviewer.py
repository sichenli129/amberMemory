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


class FakeModel:
    def __init__(self, memories):
        self.memories, self.calls = memories, []
        self.chat = self
        self.completions = self

    def create(self, **request):
        self.calls.append(request)
        message = type("M", (), {"content": json.dumps({"memories": self.memories},
                                                      ensure_ascii=False)})
        return type("R", (), {"choices": [type("C", (), {"message": message})]})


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
        self.model = FakeModel(memories)
        return Reviewer(self.ready(self.worker()), client_factory=lambda: self.model,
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
        sent = self.model.calls[0]["messages"][1]["content"]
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
        broken = self.reviewer([])
        broken.model = None
        self.model.memories = None
        self.assertEqual(broken.review("s5", path), 0)


if __name__ == "__main__":
    unittest.main()
