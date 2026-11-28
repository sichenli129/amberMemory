"""The tidiness rule, checked: no file over the size limit, and every folder's
map (its __init__.py docstring) names each of its files, so an agent can read
the map and then open only the file it needs."""

import ast
import os
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LIMIT = 400
SKIP = ("vendor", "__pycache__", ".git")


def _files(top, endings):
    for root, dirs, files in os.walk(os.path.join(REPO, top)):
        dirs[:] = [d for d in dirs if d not in SKIP]
        for name in files:
            if name.endswith(endings) and name != "icons.js":    # icons.js is generated data
                yield os.path.join(root, name)


class CodeMapTests(unittest.TestCase):
    def test_no_file_over_the_limit(self):
        long = []
        for top in ("amber_memory", "memory_system", "scripts", "tests"):
            for path in _files(top, (".py", ".js", ".css", ".html")):
                with open(path, encoding="utf-8") as fh:
                    count = sum(1 for _ in fh)
                if count > LIMIT:
                    long.append(f"{os.path.relpath(path, REPO)} ({count})")
        self.assertEqual(long, [], f"split these (soft limit {LIMIT} lines)")

    def test_every_amber_memory_module_is_on_its_folders_map(self):
        missing = []
        for root, dirs, files in os.walk(os.path.join(REPO, "amber_memory")):
            dirs[:] = [d for d in dirs if d not in SKIP and d != "static"]
            init = os.path.join(root, "__init__.py")
            if not os.path.exists(init):
                continue
            with open(init, encoding="utf-8") as fh:
                doc = ast.get_docstring(ast.parse(fh.read())) or ""
            names = [f[:-3] for f in files if f.endswith(".py") and f != "__init__.py"]
            names += [d for d in dirs if os.path.exists(os.path.join(root, d, "__init__.py"))]
            missing += [os.path.relpath(os.path.join(root, n), REPO) for n in names if n not in doc]
        self.assertEqual(missing, [], "add each to its folder's __init__.py map")

    def test_every_page_script_is_on_the_ui_map(self):
        with open(os.path.join(REPO, "amber_memory", "ui", "__init__.py"), encoding="utf-8") as fh:
            doc = fh.read()
        scripts = os.listdir(os.path.join(REPO, "amber_memory", "ui", "static", "js"))
        unnamed = [s for s in scripts if s not in doc
                   and not (s.startswith("page_") and s[5:-3] in doc)]
        self.assertEqual(unnamed, [])

    def test_every_module_says_what_it_is(self):
        bare = []
        for path in _files("amber_memory", (".py",)):
            with open(path, encoding="utf-8") as fh:
                text = fh.read()
            if text.strip() and not ast.get_docstring(ast.parse(text)) \
                    and not path.endswith("__main__.py"):
                bare.append(os.path.relpath(path, REPO))
        self.assertEqual(bare, [], "start each module with a one-line docstring")


if __name__ == "__main__":
    unittest.main()
