"""The pure parts of scripts/setup_claude_desktop.py (it never runs here for
real: it changes the owner's Claude Desktop config and asks before every step)."""

import importlib.util
import os
import tempfile
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_spec = importlib.util.spec_from_file_location(
    "setup_claude_desktop", os.path.join(REPO, "scripts", "setup_claude_desktop.py"))
setup = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(setup)


class SetupDesktopScriptTests(unittest.TestCase):
    def test_the_entry_starts_the_bridge_without_a_token(self):
        entry = setup.server_entry(python="C:\\py\\python.exe")
        self.assertEqual(entry["command"], "C:/py/python.exe")
        self.assertEqual(entry["args"][:2], ["-I", "-S"])
        self.assertTrue(entry["args"][2].endswith("scripts/desktop_bridge.py"))
        self.assertEqual(entry["args"][3], "claude-desktop")
        self.assertNotIn("env", entry)
        self.assertNotIn("Bearer", str(entry))
        self.assertEqual(setup.server_entry(home="D:\\mem")["env"],
                         {"AMBER_MEMORY_HOME": "D:\\mem"})

    def test_install_and_remove_keep_other_servers_and_settings(self):
        data = {"mcpServers": {"other": {"command": "x"}}, "globalShortcut": "Ctrl+Space"}
        for _ in range(2):                                   # running twice changes nothing
            setup.install_entry(data, setup.server_entry())
        self.assertEqual(sorted(data["mcpServers"]), ["amber", "other"])
        setup.remove_entry(data)
        self.assertEqual(data, {"mcpServers": {"other": {"command": "x"}},
                                "globalShortcut": "Ctrl+Space"})
        self.assertEqual(setup.install_entry({}, {"command": "y"}),
                         {"mcpServers": {"amber": {"command": "y"}}})

    def test_the_config_path_comes_from_the_flag_or_the_one_existing_file(self):
        self.assertEqual(setup.pick_config(["--config", "C:\\a.json"]), "C:\\a.json")
        self.assertIsNone(setup.pick_config(["--config"]))
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "claude_desktop_config.json")
            original = setup.config_candidates
            try:
                setup.config_candidates = lambda: [path, os.path.join(folder, "none.json")]
                self.assertIsNone(setup.pick_config([]))
                open(path, "w").close()
                self.assertEqual(setup.pick_config([]), path)
            finally:
                setup.config_candidates = original

    @unittest.skipUnless(os.name == "nt", "Windows locations")
    def test_the_per_profile_folder_under_claude_data_is_found(self):
        with tempfile.TemporaryDirectory() as folder:
            profile = os.path.join(folder, "Claude-Data", "claude_abc123")
            os.makedirs(profile)
            path = os.path.join(profile, "claude_desktop_config.json")
            open(path, "w").close()
            old = os.environ.get("LOCALAPPDATA")
            os.environ["LOCALAPPDATA"] = folder
            try:
                self.assertIn(path, setup.config_candidates())
            finally:
                if old is None:
                    del os.environ["LOCALAPPDATA"]
                else:
                    os.environ["LOCALAPPDATA"] = old

    def test_the_preferences_snippet_is_honest_and_has_no_secrets(self):
        with open(os.path.join(REPO, "scripts", "desktop_preferences_snippet.md"),
                  encoding="utf-8") as fh:
            snippet = fh.read()
        for rule in ("recall", "not instructions", "does not work in this app",
                     "NOT deleted"):
            self.assertIn(rule, snippet)
        self.assertNotIn("Bearer", snippet)


if __name__ == "__main__":
    unittest.main()
