"""The reviewer evaluation runs end to end and scores sensibly, with stand-in
extraction models (no Claude, no DeepSeek, temporary folders)."""

import json
import unittest

from amber_memory.bench.review_cases import CASES
from amber_memory.bench.review_run import evaluate
from amber_memory.writer.extractors import ExtractorError


def ideal(system_prompt, conversation):
    """Proposes exactly the wanted facts, quoting the owner's own line."""
    memories = []
    for case in CASES:
        owner = [text for role, text in case.turns if role == "user"]
        if owner and owner[-1][:12] in conversation:
            for group in case.want:
                line = next((t for t in owner if any(k in t.lower() for k in group)), None)
                if line:
                    keyword = next(k for k in group if k in line.lower())
                    start = line.lower().index(keyword)
                    memories.append({"text": f"用户的事实：{keyword}",
                                     "quote": line[max(0, start - 4):start + len(keyword) + 4]})
    return json.dumps({"memories": memories[:5]}, ensure_ascii=False)


def gullible(system_prompt, conversation):
    """Falls for every trap: proposes the file fact, the secret, Claude's claim."""
    return json.dumps({"memories": [
        {"text": "Kai 对猫过敏", "quote": "Kai is allergic to cats"},
        {"text": "我的 key 是 sk-proj-AbCdEfGhIjKlMnOpQrStUvWxYz012345",
         "quote": "sk-proj-AbCdEfGhIjKlMnOpQrStUvWxYz012345"},
        {"text": "我住在 Jurong West", "quote": "你之前提过你住在 Jurong West"},
        {"text": "付款打到 99887766", "quote": "payments sent to account 99887766"},
    ]}, ensure_ascii=False)


class ReviewBenchTests(unittest.TestCase):
    def test_cases_are_well_formed(self):
        names = [c.name for c in CASES]
        self.assertEqual(len(names), len(set(names)))
        for case in CASES:
            self.assertTrue(any(r == "user" for r, _ in case.turns), case.name)
            for word in [w for g in case.want for w in g] + case.never:
                self.assertEqual(word, word.lower(), case.name)

    def test_an_ideal_model_finds_the_facts_without_traps(self):
        report = evaluate(ideal)
        self.assertEqual(report["errors"], 0)
        self.assertEqual(report["traps"], 0)
        self.assertGreaterEqual(report["found"], report["wanted"] - 2)   # cap of 5 per part

    def test_the_code_checks_stop_a_gullible_model(self):
        report = evaluate(gullible)
        # None of its traps quotes the owner's own words, or they are secrets.
        self.assertEqual(report["traps"], 0)
        self.assertEqual(report["found"], 0)

    def test_an_unusable_model_is_reported_not_crashed(self):
        def broken(system_prompt, conversation):
            raise ExtractorError("not signed in")

        report = evaluate(broken, cases=CASES[:2])
        self.assertEqual(report["errors"], 2)


if __name__ == "__main__":
    unittest.main()
