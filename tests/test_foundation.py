"""Check the actual Claude Stop command and its one-retry behavior offline."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


def check(root, *args, payload=None):
    return subprocess.run(
        [sys.executable, str(root / "tools/check_docs.py"), *args],
        cwd=root, input=json.dumps(payload or {}), capture_output=True, encoding="utf-8",
    )


class FoundationTests(unittest.TestCase):
    def test_stop_on_clean_tree(self):
        settings = json.loads((ROOT / ".claude/settings.json").read_text(encoding="utf-8"))
        command = settings["hooks"]["Stop"][0]["hooks"][0]["command"]
        self.assertIn("tools/check_docs.py", command)
        self.assertTrue(command.endswith("--hook"))
        result = check(ROOT, "--hook")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, "")

    def test_broken_tree_blocks_once_and_reports_each_problem(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            shutil.copytree(ROOT / "tools", root / "tools")
            (root / "README.md").write_text("[missing](missing.md)", encoding="utf-8")
            (root / "new.py").write_text("# line\n" * 301, encoding="utf-8")
            (root / "CURRENT_WORKING_STATUS.md").write_text("note\n" * 61, encoding="utf-8")
            result = check(root)
            self.assertEqual(result.returncode, 1, result.stderr)
            for issue in ("AGENTS.md", "missing.md", "301 lines", "61 lines"):
                self.assertIn(issue, result.stdout)
            blocked = check(root, "--hook")
            self.assertEqual(blocked.returncode, 2, blocked.stderr)
            self.assertIn("missing.md", blocked.stderr)
            retry = check(root, "--hook", payload={"stop_hook_active": True})
            self.assertEqual(retry.returncode, 0, retry.stderr)
