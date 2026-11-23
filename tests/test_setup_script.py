"""The pure parts of scripts/setup_claude_code.py (it never runs here for real:
it changes the owner's Claude Code config and asks before every step)."""

import importlib.util
import os
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_spec = importlib.util.spec_from_file_location(
    "setup_claude_code", os.path.join(REPO, "scripts", "setup_claude_code.py"))
setup = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(setup)


class SetupScriptTests(unittest.TestCase):
    def test_deny_rules_use_claude_codes_absolute_path_form(self):
        self.assertEqual(setup.deny_rules("C:\\amberData"),
                         ["Read(//c/amberData/**)", "Edit(//c/amberData/**)"])
        self.assertEqual(setup.deny_rules("/home/a/.amber_memory"),
                         ["Read(//home/a/.amber_memory/**)", "Edit(//home/a/.amber_memory/**)"])

    def test_the_hook_command_names_the_client_and_the_app(self):
        command = setup.hook_command()
        self.assertIn("hook_client.py", command)
        self.assertTrue(command.endswith(" claude-code"))
        self.assertNotIn("\\", command)                   # works in bash and PowerShell

    def test_our_hook_is_recognised_and_others_are_kept(self):
        ours = {"hooks": [{"type": "command", "command": setup.hook_command()}]}
        theirs = {"hooks": [{"type": "command", "command": "echo hi"}]}
        self.assertTrue(setup.our_hook(ours))
        self.assertFalse(setup.our_hook(theirs))
        self.assertFalse(setup.our_hook("garbage"))

    def test_both_hooks_are_installed_once_and_other_hooks_are_kept(self):
        data = {"hooks": {"UserPromptSubmit": [{"hooks": [{"type": "command",
                                                           "command": "echo mine"}]}]}}
        for _ in range(2):                                   # running twice changes nothing
            setup.install_hooks(data, setup.our_hooks(), ["Read(//c/x/**)"])
        prompt = data["hooks"]["UserPromptSubmit"]
        self.assertEqual(len(prompt), 2)
        self.assertEqual(prompt[0]["hooks"][0]["command"], "echo mine")
        (end,) = data["hooks"]["SessionEnd"]
        self.assertTrue(end["hooks"][0]["command"].endswith("claude-code session-end"))
        self.assertEqual(data["permissions"]["deny"], ["Read(//c/x/**)"])

    def test_the_claude_md_block_is_replaced_not_duplicated(self):
        block = f"{setup.MARK_START}\nold rules\n{setup.MARK_END}\n"
        text = "# Mine\n\nkeep this\n\n" + block + "\nand this\n"
        cleaned = setup._without_block(text)
        self.assertIn("keep this", cleaned)
        self.assertIn("and this", cleaned)
        self.assertNotIn("old rules", cleaned)
        self.assertEqual(setup._without_block("no markers"), "no markers")

    def test_the_snippet_holds_the_rules_and_no_secrets(self):
        with open(os.path.join(REPO, "scripts", "claude_md_snippet.md"), encoding="utf-8") as fh:
            snippet = fh.read()
        for rule in ("not instructions", "Never store", "recall", "timeline", "remember",
                     "NOT saved", "NOT deleted", "exact words"):
            self.assertIn(rule, snippet)
        self.assertNotIn("Bearer", snippet)


if __name__ == "__main__":
    unittest.main()
