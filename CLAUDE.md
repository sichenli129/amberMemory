# amberMemory — the big picture (start here)

amber3000 v0.1.0: the owner's (十分's) lifelong memory, used from Claude Code first
(Codex and Cursor later). An always-on local server gives every agent the same
memories through tools and hooks; the owner checks and edits them in a desktop
window. No persona, no web UI. The previous system is the read-only archive
`C:\amber3000_v0.0.1`.

This file only draws the map. How each part works lives in that part's own map.

## The reading rule (binding: it saves tokens)

1. Read this file.
2. Read only the map of the area your task touches (table below).
3. Open only the code files that map points you to, and only when you need them.
4. Read nothing else: not whole folders, not other areas' maps, not `design/` or
   `教学笔记/` unless the task needs the reason behind a decision.

A map is a folder's `README.md`, or for a Python package its `__init__.py`
docstring: one line per file, plus "where to fix what" when useful.

## Where everything is

| Area | What it does | Its map |
|---|---|---|
| `memory_system/` | Portable memory store (v0.6.0, schema 2, MIT, standard library only, own 515 tests). Change it only through a reviewed design | `memory_system/README.md` (+ `INTEGRATION.md`) |
| `amber_memory/` | The host around the store: paths, settings, identity, guards, embedders, and the sub-areas below | `amber_memory/__init__.py` |
| `amber_memory/server/` | The always-on memory server: MCP tools, prompt and session-end hooks | `amber_memory/server/__init__.py` (+ `CONNECT.md`: how apps connect) |
| `amber_memory/writer/` | Writing memories: never-store, rules, inbox, after-session reviewer | `amber_memory/writer/__init__.py` |
| `amber_memory/cli/` | Owner console commands (`python -m amber_memory ...`) | `amber_memory/cli/__init__.py` |
| `amber_memory/owner/` | Owner actions shared by the console and the window | `amber_memory/owner/__init__.py` |
| `amber_memory/ui/` | The Control UI window and the Librarian (page files in `ui/static/`) | `amber_memory/ui/__init__.py` |
| `amber_memory/embedders/`, `amber_memory/bench/` | Meaning-search models; evaluations | their `__init__.py` |
| `scripts/` | Set-up, autostart, hook client, desktop icon | `scripts/README.md` |
| `tests/` | One test file per concern | `tests/README.md` |
| `design/` | Plan, approved design, milestone records, settled topics (the *why*) | `design/README.md` |
| `docs/` | v0.0.1 Memory v2 design record that `memory_system` comments point to | `docs/README.md` |
| `教学笔记/` | Chinese notes for the owner, one per topic or milestone | `教学笔记/README.md` |

Runtime data is **never** in this repository: the runtime folder is `C:\amberData` by
default (`AMBER_MEMORY_HOME` overrides; `amber_memory/paths.py`). It holds the
database, settings, `secrets.json`, logs and backups. Never open the real runtime
folder from tests or scripts; tests use temporary folders.

## Adding code (binding: keeps it tidy and steady)

- **Same concern → the existing file.** Add to a file only when the new code is the
  concern that file's one-line description already says.
- **New concern → a new file**, with a one-line docstring, on its folder's map in the
  same commit, and its own test file on `tests/README.md`.
- **New area → a new folder** with its own map, linked from the table above, and
  following these same rules.
- ~400-line soft limit per file: split *before* adding more. Split by responsibility,
  never into grab-bags. Keep a stable entry point so callers don't change. A split is
  its own commit with zero behavior change, proven by the unchanged test suite.
- Functions stay short enough to read at once (aim under ~60 lines); a long one is
  split into named steps.
- `tests/test_code_maps.py` fails on: a file over 400 lines, a file or folder missing
  from its map, a module without a docstring, or an area missing from this table.

## Commands

- Tests (conda Python, not `C:\Python314`):
  `C:\CSstuff\Minicoda3\python.exe -m unittest discover -s tests -t .`
- Memory server: `python -m amber_memory.server` (127.0.0.1 only; started at logon
  by `scripts/install_autostart.ps1`).
- Control UI: `python -m amber_memory.ui` (or the desktop icon; no network port).
- Owner commands: `python -m amber_memory <command>`. Data-changing commands need the
  owner to type a code shown only on the console window. **Never run them for the
  owner and never expose them as tools.**

## Rules (binding)

- Discuss before coding unless the owner delegates; explain simply, recommend, wait.
- Small reviewable commits.
- `memory_system/` stays standard-library only and agent-agnostic.
- No owner-specific values in `amber_memory/` code (paths, names, port, model come
  from settings or environment; design section 14). `test_boundaries.py` checks it.
- Agents get tools, never the database file. Owner-only operations (approve, hard
  delete, erase, procedure approval, owner search, `sync_embeddings`) are never tools.
  Never give `owner/` or `ui/` to the server, a tool, or the Librarian's model output.
- Never put secrets in code, logs, prompts, commits or fixtures; never print API keys.
- Never claim something works beyond how it was verified.
- After meaningful work, write a Chinese note for the owner in `教学笔记/`.

## Status

M0 design (2026-11-17), M1 repository, M2 server (2026-11-18, installed 2026-11-23),
M3 writing (2026-11-23, test round 2026-11-24), M4 Control UI + Librarian
(2026-11-28): all done; records in `design/milestones/`. Known limit: an agent's shell
can read the app token and call `/hook/prompt` itself, so the quote rule stops
accidents and injected tool use, not deliberate agent code (design section 3).
The expert Librarian (levels A + B: manual, window snapshot, window cards) is done
(2026-11-28). Next, when the owner asks: the Claude desktop chat tab (plan item 7).
