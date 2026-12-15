# amberMemory — Agent Rules

Built from vibe-foundation 1.1.0. This is the only always-loaded rule file
(Claude Code loads it through `CLAUDE.md`; Codex and Cursor read it directly).
General rules live in `~/.claude/constitution.md`; this file wins for this
project. Section numbers (§) refer to that constitution.

## Start of every session

1. Read `CURRENT_WORKING_STATUS.md`. It says what to do next.
2. Use `README.md` as a navigation map: go to the area the task touches and
   read that area's `README.md`. Setup and run steps: `docs/operations.md`.
3. Where available, read only the constitution sections needed for the task.
4. Before changing code: read the owning module README, the exact files you
   will change, their contracts, and their focused tests. Search for call
   sites before opening more files. Do not read the whole repository.
5. Documentation is a map, not proof. Check code and tests when behavior matters.

## Non-negotiable rules

- Dependencies point inward: channels/UI → application → domain contracts.
  Adapters implement contracts. Concrete wiring happens only in
  the server, UI and CLI entry points. (§1, §5)
- Never import another module's internals or read its private data. No shared
  mutable globals. (§1, §6)
- Importing a module has no side effects. (§1.6)
- Security and authorization uncertainty fails closed. (§1.8)
- Secrets never enter code, logs, prompts, commits, or fixtures. Each module
  gets only the secrets it needs. (§8)
- The default test command spends no money and touches no real accounts. A
  mock is never field proof. (§11)
- No unrelated cleanup inside a focused change.
- The root `README.md` holds only the blueprint and the maps. Every top-level
  directory and every module has its own `README.md`. No source file over the
  line limit in `tools/check_docs.py`; split by responsibility. (§4, §12)

## Documentation triggers

One home per fact (map: `README.md`). When you do the thing on the left, update
exactly the file on the right in the same change, and nothing else.

| You did this | Update this |
| --- | --- |
| Changed what the program can do, or its verification level | `CURRENT_VERSION.md` |
| Changed a module's public contract, owned data, config, failure behavior, or how to disable it | That module's `README.md` |
| Created a new module/package | Its `README.md`, copied from `templates/module-README.md`; its row in the module list of the directory that holds it; the diagram in `docs/architecture.md` |
| Created a new top-level directory | Its `README.md`; its row in the navigation map of `README.md` |
| Added, removed, or repurposed a file inside a directory whose README lists its files | That directory's `README.md` |
| Changed setup, run commands, or scheduled jobs | `docs/operations.md` |
| Changed dependency direction or a system flow | `docs/architecture.md` |
| Changed how to run tests or verify work | `docs/testing.md` |
| Started designing a new capability | `docs/design/<name>.md` from `templates/design.md` |
| Made a hard-to-reverse choice (storage, framework, protocol, security model) | `docs/decisions/NNNN-<slug>.md` from `templates/adr.md` |
| Added a top-level document | The maps in `README.md` |
| Added a `docs/` entry | The table in `docs/README.md` and the `docs/` row in `README.md` |
| Finished a session of meaningful work | `CURRENT_WORKING_STATUS.md`, via `/handoff` |
| Changed only internals, with no documented behavior affected | Nothing. No churn. |

Never write implementation status ("implemented", "placeholder", "not yet")
anywhere except `CURRENT_VERSION.md`. `tools/check_docs.py` enforces this and
runs on Claude Code Stop. In other clients run it before finishing.

## Ask first

Discuss with the user before: large or cross-module changes, security or
privacy changes, new external services or dependencies, schema migrations, and
anything hard to reverse.

## The reading rule

Read the handoff and the relevant map only. Follow its pointers to the exact
files and tests needed. Open historical designs or teaching notes only for rationale.
Python packages keep file-by-file maps in their __init__.py docstrings.

## Adding code

- **Same concern → the existing file.** Add to a file only when the new code is the
  concern that file's one-line description already says.
- **New concern → a new file**, with a one-line docstring, on its folder's map in the
  same commit, and its own test file on `tests/README.md`.
- **New area → a new folder** with its own map, linked from the root README map, and
  following these same rules.
- Use 300 lines per source file. Legacy ceilings are in [the checker settings](tools/source_limits.json). Split before adding more. Split by responsibility,
  never into grab-bags. Keep a stable entry point so callers don't change. A split is
  its own commit with zero behavior change, proven by the unchanged test suite.
- Functions stay short enough to read at once (aim under ~60 lines); a long one is
  split into named steps.
- `tests/test_code_maps.py` fails on: a file over 400 lines, a file or folder missing
  from its map, a module without a docstring, or an area missing from the root README.

## Rules (binding)

- Discuss before coding unless the owner delegates; explain simply, recommend, wait.
- Small reviewable commits.
- `memory_system/` stays standard-library only and agent-agnostic.
- No owner-specific values in `amber_memory/` code (paths, names, port, model come
  from settings or environment; design section 14). `test_boundaries.py` checks it.
- Agents get tools, never the database file. Owner-only operations (approve, hard
  delete, erase, procedure approval, owner search, `sync_embeddings`) are never tools.
  Never give `amber_memory/owner/` or `amber_memory/ui/` to the server, a tool, or the Librarian's model output.
- Never put secrets in code, logs, prompts, commits or fixtures; never print API keys.
- Never claim something works beyond how it was verified.
- After meaningful work, write a Chinese note for the owner in `教学笔记/`.
- Preserve the raw prompt for evidence. Only preprocess the automatic search query.
- Owner confirmation codes must be entered by the owner. Never run those commands for them.
- Keep runtime data outside this checkout. Use temporary homes and fake clients in tests.
- Use [the testing guide](docs/testing.md) for commands. Check the module map and associated test map together.
