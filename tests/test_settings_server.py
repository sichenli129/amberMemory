"""Settings added in M2: the per-project off list and the server port.
Temporary runtime folder only."""

import os
import unittest

from amber_memory import settings
from tests.clikit import CliTestBase


class ProjectOffTests(CliTestBase):
    def test_a_folder_and_everything_below_it(self):
        base = os.path.join(self.tmp.name, "work", "secret-client")
        settings.set_project_off(self.paths, base, True)
        self.assertTrue(settings.project_is_off(self.paths, base))
        self.assertTrue(settings.project_is_off(self.paths, os.path.join(base, "src")))
        self.assertFalse(settings.project_is_off(self.paths, base + "-other"))
        self.assertFalse(settings.project_is_off(self.paths, os.path.dirname(base)))
        self.assertFalse(settings.project_is_off(self.paths, None))
        self.assertFalse(settings.project_is_off(self.paths, ""))

    def test_on_again_and_no_duplicates(self):
        base = os.path.join(self.tmp.name, "proj")
        settings.set_project_off(self.paths, base, True)
        settings.set_project_off(self.paths, base + os.sep, True)
        self.assertEqual(len(settings.stored_project_off(self.paths)), 1)
        settings.set_project_off(self.paths, base, False)
        self.assertFalse(settings.project_is_off(self.paths, base))

    def test_garbage_reads_as_nothing_off(self):
        os.makedirs(self.home)
        with open(self.paths.settings, "w", encoding="utf-8") as fh:
            fh.write('{"project_off": "C:/x"}')
        self.assertEqual(settings.stored_project_off(self.paths), [])

    def test_cli_off_runs_unattended_but_on_needs_the_console(self):
        self.run_cli("init")
        base = os.path.join(self.tmp.name, "proj")
        code, out = self.run_cli("project-off", base, human=False)
        self.assertEqual(code, 0)
        self.assertTrue(settings.project_is_off(self.paths, base))
        code, out = self.run_cli("project-on", base, human=False)
        self.assertEqual(code, 1)
        self.assertTrue(settings.project_is_off(self.paths, base))
        code, out = self.run_cli("project-on", base)
        self.assertEqual(code, 0)
        self.assertFalse(settings.project_is_off(self.paths, base))


class PortTests(CliTestBase):
    def test_default_and_validation(self):
        self.assertEqual(settings.server_port(self.paths), 47330)
        settings.set_server_port(self.paths, 50123)
        self.assertEqual(settings.server_port(self.paths), 50123)
        for bad in (80, 70000, "47330", True, None):
            with self.assertRaises(ValueError, msg=bad):
                settings.set_server_port(self.paths, bad)


if __name__ == "__main__":
    unittest.main()
