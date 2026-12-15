# tools

Maintenance scripts for the repository itself, not part of the program.

| File | Responsible for |
| --- | --- |
| `check_docs.py` | Mechanical checks of the documentation structure, area READMEs, and source file length; also run by the Claude Code stop hook in `../.claude/settings.json` |

Run: `python tools/check_docs.py` (exit 1 and a list of problems if any).
Its settings block at the top holds the project-specific paths and limits.

[Source ceilings](source_limits.json) freeze files longer than 300 lines at
migration. Lower the ceiling when splitting a file. All other files use 300.
The host suite also enforces its independent 400-line ceiling. Historical
milestones, old specifications and teaching notes may quote paths from other
checkouts. Explicit links and template fields are checked even there.

After structural checks pass, the checker runs [code map tests](../tests/test_code_maps.py) to catch omissions in package docstrings and test maps.
