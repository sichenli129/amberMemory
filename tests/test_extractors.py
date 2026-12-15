"""The extraction-model adapters. The `claude -p` adapter is tested against a
stand-in script (never the real CLI): its arguments, its isolation, and its
error handling. The DeepSeek adapter is tested with a fake client."""

import json
import os
import subprocess
import sys
import tempfile
import unittest

from amber_memory.writer import extractors

STAND_IN = r'''
import json, os, sys
sys.stdin.reconfigure(encoding="utf-8")
record = {"argv": sys.argv[1:], "stdin": sys.stdin.read(), "cwd": os.getcwd(),
          "hook_off": os.environ.get("AMBER_MEMORY_HOOK_OFF"),
          "token": os.environ.get("AMBER_MEMORY_TOKEN")}
open(os.environ["RECORD"], "w", encoding="utf-8").write(json.dumps(record))
mode = os.environ.get("MODE", "ok")
if mode == "ok":
    print(json.dumps({"type": "result", "is_error": False, "result": '{"memories": []}'}))
elif mode == "error":
    print(json.dumps({"type": "result", "is_error": True, "result": "Not logged in"}))
    sys.exit(1)
else:
    print("garbage")
'''


class ClaudeCliTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        script = os.path.join(self.tmp.name, "fake_claude.py")
        with open(script, "w", encoding="utf-8") as fh:
            fh.write(STAND_IN)
        if os.name == "nt":
            self.cli = os.path.join(self.tmp.name, "claude.cmd")
            # Keep batch text ASCII. Let Windows expand both Unicode paths
            # at runtime, independent of the active console code page.
            from unittest.mock import patch
            interpreter = patch.dict(os.environ, AMBER_TEST_PYTHON=sys.executable)
            interpreter.start()
            self.addCleanup(interpreter.stop)
            with open(self.cli, "w", encoding="ascii") as fh:
                fh.write('@"%AMBER_TEST_PYTHON%" "%~dp0fake_claude.py" %*\n')
        else:
            self.cli = os.path.join(self.tmp.name, "claude")
            with open(self.cli, "w", encoding="utf-8") as fh:
                fh.write(f'#!/bin/sh\nexec "{sys.executable}" "{script}" "$@"\n')
            os.chmod(self.cli, 0o755)
        self.record = os.path.join(self.tmp.name, "record.json")
        os.environ["RECORD"] = self.record
        self.addCleanup(os.environ.pop, "RECORD", None)
        self.addCleanup(os.environ.pop, "MODE", None)

    def seen(self):
        with open(self.record, encoding="utf-8") as fh:
            return json.load(fh)

    def test_it_runs_isolated_and_sends_the_conversation_on_stdin(self):
        os.environ["AMBER_MEMORY_TOKEN"] = "must-not-reach-the-reviewer"
        self.addCleanup(os.environ.pop, "AMBER_MEMORY_TOKEN", None)
        extract = extractors.claude_cli_extractor("sonnet", cli=self.cli)
        self.assertEqual(extract("SYSTEM RULES", "USER: 我对花生过敏"), '{"memories": []}')
        seen = self.seen()
        argv = seen["argv"]
        self.assertIn("-p", argv)
        self.assertEqual(argv[argv.index("--setting-sources") + 1], "project")
        self.assertIn("--strict-mcp-config", argv)
        self.assertIn("--no-session-persistence", argv)
        self.assertEqual(argv[argv.index("--tools") + 1], "")
        self.assertEqual(argv[argv.index("--model") + 1], "sonnet")
        self.assertEqual(argv[argv.index("--system-prompt") + 1], "SYSTEM RULES")
        self.assertIn("USER: 我对花生过敏", seen["stdin"])
        self.assertIn("not a conversation with you", seen["stdin"])     # framed as data
        self.assertEqual(seen["hook_off"], "1")
        self.assertIsNone(seen["token"])                                # layer 3
        self.assertEqual(argv[argv.index("--mcp-config") + 1], '{"mcpServers": {}}')
        refused = argv[argv.index("--disallowedTools") + 1].split(",")
        self.assertEqual(set(refused), set(extractors.AMBER_TOOLS))
        self.assertIn("mcp__amber__remember", refused)
        self.assertNotIn("amberMemory", seen["cwd"])            # an empty temporary folder

    def test_not_signed_in_or_garbage_raises(self):
        extract = extractors.claude_cli_extractor(cli=self.cli)
        for mode in ("error", "garbage"):
            os.environ["MODE"] = mode
            with self.assertRaises(extractors.ExtractorError, msg=mode):
                extract("s", "c")

    def test_the_setting_chooses_the_backend(self):
        self.assertIsNotNone(extractors.for_settings(None, "claude-cli"))
        self.assertIsNotNone(extractors.for_settings(None, "claude-cli:opus"))
        self.assertIsNotNone(extractors.for_settings(None, "deepseek-v4-pro"))


class DeepSeekTests(unittest.TestCase):
    def test_it_sends_system_and_conversation(self):
        calls = []

        class Client:
            class chat:
                class completions:
                    @staticmethod
                    def create(**request):
                        calls.append(request)
                        message = type("M", (), {"content": '{"memories": []}'})
                        return type("R", (), {"choices": [type("C", (), {"message": message})]})

        extract = extractors.deepseek_extractor(None, "deepseek-v4-pro", client=Client)
        self.assertEqual(extract("S", "C"), '{"memories": []}')
        self.assertEqual([m["content"] for m in calls[0]["messages"]], ["S", "C"])


class JsonObjectTests(unittest.TestCase):
    def test_tolerant_parsing(self):
        self.assertEqual(extractors.json_object('{"a": 1}'), {"a": 1})
        self.assertEqual(extractors.json_object('Sure!\n```json\n{"a": 2}\n```'), {"a": 2})
        self.assertIsNone(extractors.json_object("no json here"))
        self.assertIsNone(extractors.json_object(None))


class HookClientSilenceTests(unittest.TestCase):
    def test_the_hook_client_does_nothing_inside_the_reviewers_run(self):
        hook = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                            "scripts", "hook_client.py")
        done = subprocess.run([sys.executable, hook, "claude-code"], input=b'{"prompt": "x"}',
                              capture_output=True, timeout=30,
                              env=dict(os.environ, AMBER_MEMORY_HOOK_OFF="1",
                                       AMBER_MEMORY_HOME=tempfile.gettempdir()))
        self.assertEqual((done.returncode, done.stdout), (0, b""))


if __name__ == "__main__":
    unittest.main()
