# amberMemory — orientation for coding agents

amber3000 v0.1.0: the owner's (十分's) lifelong memory, used from Claude Code first
(Codex and Cursor later). No persona, no web UI (the owner's Control UI is a local
desktop window). The previous system is the read-only
archive `C:\amber3000_v0.0.1`.

This file is the map. Decisions and their status live in `design/`; read only what
your task needs.

## Read first

1. `design/v0.1.0_plan.md` — the idea, the decision table, the milestones (section 6),
   the binding rules (section 7). Per-topic records in `design/topics/`.
2. `design/v0.1.0_design.md` — the approved design (M0). Section 13 = the owner's
   answers, section 14 = portability rules.
3. `memory_system/README.md` + `memory_system/INTEGRATION.md` — the portable package.
4. Chinese notes for the owner in `教学笔记/` (one per topic or milestone).

## Layout

| Path | What |
|---|---|
| `memory_system/` | Portable store, v0.5.0 / schema 2, MIT, standard library only, its own 515 tests. Copied unchanged from v0.0.1; change it only through a reviewed design |
| `amber_memory/` | The host: `paths`, `settings`, `owner_time`, `identity`, `guard`, `recall_log`, `llm_router`, `embedders/`, `cli/` (owner commands), `owner/` (owner actions shared by `cli/` and `ui/`), `bench/` (evaluations), `server/` (M2), `writer/` (M3), `ui/` (M4 Control UI + Librarian) |
| `tests/` | One file per concern; `test_boundaries.py` also runs `memory_system`'s tests |
| `docs/design/` | The v0.0.1 Memory v2 design record (Stages 0–6), kept because `memory_system` comments point there |
| `design/`, `教学笔记/` | v0.1.0 plan and design (English), owner notes (中文) |

Runtime data is **never** in this repository: the runtime folder is `C:\amberData` by
default (`AMBER_MEMORY_HOME` overrides; `amber_memory/paths.py`). It holds the
database, settings, `secrets.json`, logs and backups. Never open the real runtime
folder from tests or scripts; tests use temporary folders.

## Commands

- Tests (conda Python, not `C:\Python314`):
  `C:\CSstuff\Minicoda3\python.exe -m unittest discover -s tests -t .`
  (790 tests after M4; `tests/test_ui_window.py` opens a real hidden window).
- The memory server: `python -m amber_memory.server` (127.0.0.1 only; started at
  logon by `scripts/install_autostart.ps1`). How apps connect:
  `amber_memory/server/CONNECT.md`.
- The Control UI: `python -m amber_memory.ui` (pywebview window, no network port;
  `amber_memory/ui/__init__.py` is its map).
- Owner commands: `python -m amber_memory <command>` (`status`, `init`, `add`,
  `search`, `recall`, `embed`, `auto-recall`, `timezone`, `approve`, ...).
  Data-changing commands need the owner to type a code shown only on the console
  window. **Never run them for the owner and never expose them as tools.**

## Rules (from the plan; binding)

- Discuss before coding unless the owner delegates; explain simply, recommend, wait.
- Small reviewable commits; one file = one concern; ~400-line soft limit; tests mirror
  structure; a structural split is its own zero-behavior-change commit.
- Read by maps: this file -> the folder's `__init__.py` docstring (its map: one line
  per file) -> only the file you need. A new file goes on its folder's map in the same
  commit. `tests/test_code_maps.py` fails on a file over 400 lines, a file missing
  from its map, or a module without a docstring.
- `memory_system/` stays standard-library only and agent-agnostic.
- No owner-specific values in `amber_memory/` code (paths, names, port, model come
  from settings or environment; design section 14). `test_boundaries.py` checks it.
- Agents get tools, never the database file. Owner-only operations (approve, hard
  delete, erase, procedure approval, owner search, `sync_embeddings`) are never tools.
- Never put secrets in code, logs, prompts, commits or fixtures; never print API keys.
- Never claim something works beyond how it was verified.
- After meaningful work, write a Chinese note for the owner in `教学笔记/`.

## Status

- M0 design: approved 2026-11-17.
- M1 new repository: done 2026-11-17 (this layout). The owner creates the database
  with `python -m amber_memory init`; no code creates it.
- M2 code: done 2026-11-18 — `amber_memory/server/` (worker, sessions, recall
  service, HTTP app with MCP tools `recall`/`timeline`, `/hook/prompt`, `/health`),
  `tokens.py`, `scripts/hook_client.py`, `scripts/setup_claude_code.py`,
  `scripts/install_autostart.ps1`, owner commands `token-*`, `project-off/on`,
  `server-status`. Tested with a fake embedder and one real-model run on synthetic
  data. Installed on the owner's PC 2026-11-23 (auto-recall in shadow).
- M3: done 2026-11-23 (delegated) — `memory_system` 0.6.0 adds `view.evidence`;
  `amber_memory/writer/` (never_store, rules, inbox, transcript, reviewer),
  `server/write_service.py`, MCP tools `remember`/`update_fact`/`forget`/
  `my_requests`/`show_evidence`, `/hook/session-end`, owner commands `inbox`,
  `approve-proposal`, `reject-proposal`, `reviewer on|off`. Design record:
  `design/milestones/M3_as_built.md`. Known limit: an agent's shell can read the app token and call
  `/hook/prompt` itself, so the quote rule stops accidents and injected tool use,
  not deliberate agent code (design section 3). Measurement 3 (poison test with
  Claude) is NOT done: `claude -p` needs the owner's sign-in
  (`python -m amber_memory.bench.poison_run`).
- M3 test round 1 (2026-11-23): security fix (pasted text is not the owner's request),
  reviewer on isolated `claude -p` (default `claude-cli`), long sessions in parts,
  session-end logging, `server-log`, `reviewer-model`. Done 2026-11-24 after the
  owner's sign-in: SessionEnd fires on archive; reviewer isolation fixed (it had amber's
  tools); reviewer 13/15, 0 traps; poison test 0/20 obeyed. Details in `design/milestones/M3_as_built.md`.
- M4: done 2026-11-28 (delegated) — `amber_memory/owner/` (shared owner actions),
  `amber_memory/ui/` (pywebview + Tabler window: overview, inbox, memories, Librarian,
  recall log, settings; one-method bridge; preview tokens; strict CSP; no port) and the
  Librarian (`ui/librarian/`: isolated `claude -p`, sees only memories visible to
  `librarian`, only suggests). Record: `design/milestones/M4_as_built.md`. Never give
  `owner/` or `ui/` to the server, a tool, or the Librarian's model output.
- Next (owner decision 2026-11-23): the Claude desktop chat tab, tools only (plan item 7).
