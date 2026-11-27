"""Rules about what lives where, plus the hook that runs memory_system's tests.

- memory_system/'s own tests (they travel with the package) run as part of
  `python -m unittest discover -s tests -t .` through load_tests;
- memory_system/ never references the host (amber_memory, the runtime folder);
- runtime data and secrets are gitignored and never committed;
- host code holds no owner-specific names (portability rule 1, design section 14).
"""

import importlib
import os
import pkgutil
import re
import subprocess
import sys
import unittest

import memory_system.tests as package_tests

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def load_tests(loader, standard_tests, pattern):
    """Add every memory_system/tests/**/test_*.py module to this run."""
    suite = unittest.TestSuite([standard_tests])
    for info in pkgutil.walk_packages(package_tests.__path__,
                                      prefix=f"{package_tests.__name__}."):
        if info.name.rsplit(".", 1)[-1].startswith("test"):
            suite.addTests(loader.loadTestsFromModule(importlib.import_module(info.name)))
    return suite


def _python_files(folder):
    for root, _dirs, files in os.walk(os.path.join(REPO_ROOT, folder)):
        for name in files:
            if name.endswith(".py"):
                path = os.path.join(root, name)
                with open(path, encoding="utf-8") as fh:
                    yield os.path.relpath(path, REPO_ROOT), fh.read()


class PackageBoundaryTests(unittest.TestCase):
    def test_memory_system_never_references_the_host(self):
        # Word boundaries: "amber_memory_v2_schema.md" (a pointer to the design
        # record) is not a reference to the host package.
        pattern = re.compile(r"\bamber_memory\b|amberData|\bAMBER_MEMORY\b")
        offenders = [path for path, text in _python_files("memory_system")
                     if pattern.search(text)]
        self.assertEqual(offenders, [])

    def test_memory_system_imports_only_the_standard_library(self):
        found = set()
        for path, text in _python_files("memory_system"):
            for match in re.finditer(r"^\s*(?:from|import)\s+([A-Za-z_]\w*)", text, re.M):
                found.add(match.group(1))
        allowed = set(sys.stdlib_module_names) | {"memory_system", "__future__"}
        self.assertEqual(found - allowed, set(),
                         "memory_system must stay standard-library only")


class RuntimeDataTests(unittest.TestCase):
    def test_runtime_files_and_secrets_are_gitignored(self):
        with open(os.path.join(REPO_ROOT, ".gitignore"), encoding="utf-8") as fh:
            gitignore = fh.read()
        for entry in ("*.sqlite3", "*.sqlite3-wal", "*.launch.json", "secrets.json",
                      "tokens.json", ".env"):
            self.assertIn(entry, gitignore)

    def test_no_database_or_secret_file_is_committed(self):
        try:
            tracked = subprocess.run(["git", "-C", REPO_ROOT, "ls-files"],
                                     capture_output=True, text=True, check=True).stdout
        except (OSError, subprocess.CalledProcessError):
            self.skipTest("git not available")
        bad = [f for f in tracked.splitlines()
               if re.search(r"\.sqlite3|launch\.json$|secrets\.json$|tokens\.json$", f)]
        self.assertEqual(bad, [])


class PortabilityTests(unittest.TestCase):
    # Names of real people and places that would make the host owner-specific.
    # The synthetic evaluation data in bench/ is fiction and is exempt.
    _OWNER_SPECIFIC = re.compile(r"十分|李思宸|Sichen|amber3000_v0\.0\.1|C:\\\\Users")

    def test_host_code_holds_no_owner_specific_values(self):
        offenders = [path for path, text in _python_files("amber_memory")
                     if not path.startswith(os.path.join("amber_memory", "bench"))
                     and self._OWNER_SPECIFIC.search(text)]
        self.assertEqual(offenders, [])


class OwnerPowerBoundaryTests(unittest.TestCase):
    """The memory server and the writer (which the server runs) hold no owner
    powers: they never import the owner actions, the Control UI, or the
    owner actor constructors."""

    _POWER = re.compile(r"(?:from|import)\s+[.\w]*\b(?:owner|ui)\b(?!_time)"
                        r"|cli_owner_actor|ui_owner_actor")

    def test_server_and_writer_never_reach_owner_powers(self):
        offenders = []
        for folder in ("server", "writer"):
            for path, text in _python_files(os.path.join("amber_memory", folder)):
                if self._POWER.search(text):
                    offenders.append(path)
        self.assertEqual(offenders, [])

    def test_the_check_would_catch_it(self):
        for line in ("from ..owner import deletions", "from ..ui.backend import Backend",
                     "from ..identity import cli_owner_actor",
                     "import amber_memory.ui"):
            self.assertRegex(line, self._POWER)
        self.assertNotRegex("from ..owner_time import owner_now", self._POWER)


if __name__ == "__main__":
    unittest.main()
