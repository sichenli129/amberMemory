# tests/ — map

One file per concern; the name says which code it covers. Open only the file for
the code you changed. Run all (conda Python):
`C:\CSstuff\Minicoda3\python.exe -m unittest discover -s tests -t .`
Every test uses a temporary runtime folder and synthetic text, never `C:\amberData`.

| Covers | Test files |
|---|---|
| Shared helpers (not tests) | `clikit.py` (fake console window), `serverkit.py` (temporary server runtime), `uikit.py` (fresh database for the UI) |
| Project rules | `test_foundation.py` (documentation and Stop hook), `test_boundaries.py` (what may import what; also runs `memory_system`'s own tests), `test_code_maps.py` (size limit, folder maps, docstrings, the reading rule) |
| Settings, paths, tokens | `test_cli.py` (paths, switch, identity, lifecycle), `test_settings.py`, `test_settings_server.py`, `test_tokens.py` |
| Owner commands (`amber_memory/cli/`) | `test_cli_add.py`, `test_cli_backups.py`, `test_cli_gate.py`, `test_cli_inbox.py`, `test_cli_recall.py`, `test_cli_review.py`, `test_cli_search.py`, `test_cli_settings.py`, `test_cli_upgrade.py`, `test_cli_vectors.py` |
| Owner actions (`amber_memory/owner/`) | `test_owner_actions.py` |
| Embedders and Router | `test_embedders.py`, `test_llm_router.py` |
| Memory server (`amber_memory/server/`) | `test_prompt_router.py`, `test_server_app.py`, `test_server_recall_service.py`, `test_server_sessions.py`, `test_server_worker.py`, `test_server_write_service.py`, `test_server_probe.py`, `test_usage_log.py` (one line per tool call) |
| Writer (`amber_memory/writer/`) | `test_extractors.py`, `test_inbox_and_holding.py`, `test_never_store.py`, `test_reviewer.py` |
| Evaluations (`amber_memory/bench/`) | `test_bench.py`, `test_recall_bench.py`, `test_answer_bench.py`, `test_review_bench.py` |
| Control UI (`amber_memory/ui/`) | `test_ui_bridge.py`, `test_ui_inbox.py`, `test_ui_memories.py`, `test_ui_status.py`, `test_ui_librarian.py`, `test_ui_librarian_expert.py` (manual, window snapshot, window cards), `test_ui_lenient_json.py`, `test_ui_static.py`, `test_ui_window.py` (a real hidden window) |
| Scripts (`scripts/`) | `test_setup_script.py`, `test_setup_desktop_script.py`, `test_desktop_bridge.py` (Claude Desktop's stdio bridge against a real server), `test_desktop_shortcut.py` |

A new test file goes in this table in the same commit (`test_code_maps.py` checks).

test_work.py — Work MCP handoff, hooks, stale revisions and owner controls.
