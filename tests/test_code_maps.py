"""The tidiness and reading rules (AGENTS.md), checked: the root map names every
area and states the rules; every folder's map (README.md, or a package's
__init__.py docstring) names each of its files; no file over the size limit,
no function over the length limit; every module says what it is. So an agent
reads AGENTS.md, then one map, then only the file it needs."""

import ast
import os
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LIMIT = 400
FUNCTION_LIMIT = 60
# Areas mapped by a README.md (not Python packages, or tests/ whose map is a README).
README_AREAS = ("scripts", "tests", "design", "docs", "教学笔记")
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


    def test_no_function_over_the_limit(self):
        long = []
        for top in ("amber_memory", "scripts"):
            for path in _files(top, (".py",)):
                with open(path, encoding="utf-8") as fh:
                    tree = ast.parse(fh.read())
                for node in ast.walk(tree):
                    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                        size = node.end_lineno - node.lineno + 1
                        if size > FUNCTION_LIMIT:
                            long.append(f"{os.path.relpath(path, REPO)} {node.name} ({size})")
        self.assertEqual(long, [], f"split into named steps (limit {FUNCTION_LIMIT} lines)")

    def test_root_map_names_every_area_and_states_the_rules(self):
        with open(os.path.join(REPO, "CLAUDE.md"), encoding="utf-8") as fh:
            self.assertEqual(fh.read().strip(), "@AGENTS.md")
        with open(os.path.join(REPO, "AGENTS.md"), encoding="utf-8") as fh:
            rules = fh.read()
        with open(os.path.join(REPO, "README.md"), encoding="utf-8") as fh:
            root = fh.read()
        self.assertIn("## Where everything is", root)
        for heading in ("## The reading rule", "## Adding code"):
            self.assertIn(heading, rules)
        areas = [d for d in os.listdir(REPO) if os.path.isdir(os.path.join(REPO, d))
                 and not d.startswith(".") and d not in SKIP]
        self.assertEqual([a for a in areas if f"`{a}/" not in root], [],
                         "add each top-level folder to README.md's map")
        unmapped = [a for a in areas if not os.path.exists(os.path.join(REPO, a, "README.md"))
                    and not os.path.exists(os.path.join(REPO, a, "__init__.py"))]
        self.assertEqual(unmapped, [], "give each area a README.md map")

    def test_every_file_is_on_its_areas_readme_map(self):
        missing = []
        for area in README_AREAS:
            with open(os.path.join(REPO, area, "README.md"), encoding="utf-8") as fh:
                doc = fh.read()
            for root, dirs, files in os.walk(os.path.join(REPO, area)):
                dirs[:] = [d for d in dirs if d not in SKIP]
                missing += [os.path.relpath(os.path.join(root, f), REPO) for f in files
                            if f not in ("README.md", "__init__.py") and f not in doc]
        self.assertEqual(missing, [], "add each file to its area's README.md")


if __name__ == "__main__":
    unittest.main()
