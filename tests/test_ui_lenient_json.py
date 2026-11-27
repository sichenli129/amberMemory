"""Reading the Librarian's JSON with stray double quotes inside text."""

import unittest

from amber_memory.ui.librarian.lenient_json import parse


class LenientJsonTests(unittest.TestCase):
    def test_the_answer_seen_on_2026_11_28(self):
        raw = ('```json\n{\n  "reply": "有的！内容都是"你养了一只叫团子的萨摩耶"。建议删掉一条。",\n'
               '  "actions": [\n    {"kind": "delete", "memory": "m3", "why": "与 m2 重复"}\n  ]\n}\n```')
        data = parse(raw)
        self.assertEqual(data["reply"], "有的！内容都是\"你养了一只叫团子的萨摩耶\"。建议删掉一条。")
        self.assertEqual(data["actions"][0]["memory"], "m3")

    def test_good_json_is_unchanged_and_garbage_is_none(self):
        self.assertEqual(parse('{"reply": "a \\"b\\"", "actions": []}')["reply"], 'a "b"')
        self.assertIsNone(parse("no json here"))
        self.assertIsNone(parse(""))


if __name__ == "__main__":
    unittest.main()
