"""App tokens (amber_memory/tokens.py): hashes on disk, the plain token only in
the app's own file, never printed. Temporary runtime folder only."""

import json
import unittest

from amber_memory import tokens
from memory_system import ValidationError
from tests.clikit import CliTestBase


class TokenTests(CliTestBase):
    def read_token(self, agent):
        with open(tokens.client_token_path(self.paths, agent), encoding="utf-8") as fh:
            return fh.read().strip()

    def test_a_new_token_maps_to_its_agent_and_only_its_hash_is_stored(self):
        path = tokens.new_token(self.paths, "claude-code")
        token = self.read_token("claude-code")
        self.assertTrue(path.endswith("claude-code.token"))
        self.assertGreaterEqual(len(token), 40)
        with open(self.paths.tokens, encoding="utf-8") as fh:
            stored = fh.read()
        self.assertNotIn(token, stored)
        book = tokens.TokenBook(self.paths)
        self.assertEqual(book.agent_for(f"Bearer {token}"), "claude-code")
        self.assertEqual(tokens.agents(self.paths), ["claude-code"])

    def test_unknown_missing_or_malformed_headers_are_nobody(self):
        tokens.new_token(self.paths, "claude-code")
        book = tokens.TokenBook(self.paths)
        for header in (None, "", "Bearer ", "Bearer nope", "Basic abc",
                       self.read_token("claude-code")):           # no "Bearer "
            self.assertIsNone(book.agent_for(header), header)

    def test_a_new_token_replaces_the_old_one_and_revoke_removes_it(self):
        tokens.new_token(self.paths, "claude-code")
        old = self.read_token("claude-code")
        book = tokens.TokenBook(self.paths)
        self.assertEqual(book.agent_for(f"Bearer {old}"), "claude-code")
        tokens.new_token(self.paths, "claude-code")
        new = self.read_token("claude-code")
        self.assertIsNone(book.agent_for(f"Bearer {old}"))         # file re-read
        self.assertEqual(book.agent_for(f"Bearer {new}"), "claude-code")
        tokens.new_token(self.paths, "codex")
        self.assertTrue(tokens.revoke(self.paths, "claude-code"))
        self.assertIsNone(book.agent_for(f"Bearer {new}"))
        self.assertEqual(tokens.agents(self.paths), ["codex"])
        self.assertFalse(tokens.revoke(self.paths, "claude-code"))

    def test_agent_ids_are_short_slugs(self):
        for bad in ("", "../escape", "two words", "x" * 65):
            with self.assertRaises(ValidationError, msg=bad):
                tokens.new_token(self.paths, bad)

    def test_a_damaged_tokens_file_means_nobody(self):
        tokens.new_token(self.paths, "claude-code")
        token = self.read_token("claude-code")
        with open(self.paths.tokens, "w", encoding="utf-8") as fh:
            fh.write("not json")
        self.assertIsNone(tokens.TokenBook(self.paths).agent_for(f"Bearer {token}"))
        with open(self.paths.tokens, "w", encoding="utf-8") as fh:
            json.dump({"tokens": ["wrong shape"]}, fh)
        self.assertIsNone(tokens.TokenBook(self.paths).agent_for(f"Bearer {token}"))


class TokenCliTests(CliTestBase):
    def setUp(self):
        super().setUp()
        self.run_cli("init")

    def test_token_commands_are_gated_and_never_print_the_token(self):
        code, out = self.run_cli("token-new", "claude-code", human=False)
        self.assertEqual(code, 1)
        self.assertEqual(tokens.agents(self.paths), [])
        code, out = self.run_cli("token-new", "claude-code")
        self.assertEqual(code, 0)
        with open(tokens.client_token_path(self.paths, "claude-code"), encoding="utf-8") as fh:
            token = fh.read().strip()
        self.assertNotIn(token, out)
        self.assertNotIn(token, self.console.text)
        code, out = self.run_cli("tokens", human=False)
        self.assertIn("claude-code", out)
        code, out = self.run_cli("token-revoke", "claude-code", human=False)
        self.assertEqual(code, 1)
        code, out = self.run_cli("token-revoke", "claude-code")
        self.assertIn("removed", out)
        code, out = self.run_cli("token-new", "two words")
        self.assertEqual(code, 1)


if __name__ == "__main__":
    unittest.main()
