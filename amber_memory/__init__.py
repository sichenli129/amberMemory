"""amber_memory: the host around memory_system on the owner's PC (the map).

memory_system/ is the portable store (standard library only, its own README).
Everything owner- and PC-specific lives here. Read only the part your task needs.

work.py      Work project snapshots and versioned updates

Folders (each __init__.py is that folder's map):
  server/      the always-on memory server: MCP tools, prompt hook, recall (M2)
  writer/      writing memories: never-store, rules, inbox, reviewer (M3)
  owner/       owner actions shared by cli/ and ui/ (preview, then change)
  cli/         the owner's console commands: python -m amber_memory <command>
  ui/          the desktop Control UI and the Librarian: python -m amber_memory.ui
  embedders/   meaning-search models (local Qwen3 by default)
  bench/       evaluations on synthetic data (never the real database)

Single files:
  paths.py         where the runtime folder and its files are
  settings.py      the switches in settings.json (enabled, auto-recall, reviewer, ...)
  identity.py      who may act as the owner, and agent actors
  tokens.py        app tokens for the server (stored hashed)
  owner_time.py    "now" in the owner's timezone
  guard.py         the note put in front of recalled memories
  recall_log.py    what auto-recall gave each message (ids only)
  usage_log.py     one line per MCP tool call: outcome, ids, ms (no text)
  llm_router.py    an LLM alternative to the rule Router (evaluation only)
  server_probe.py  is the memory server running? (stdlib, no server import)
  __main__.py      python -m amber_memory  ->  cli.run.main

Where to fix what: a recall problem -> server/recall_service.py; a write refused
or allowed wrongly -> writer/rules.py; an inbox approval -> owner/proposals.py;
a page of the window -> ui/static/js/page_<name>.js plus ui/<part>_api.py.
"""
