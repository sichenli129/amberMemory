# amberMemory

**A personal long-term memory server for AI agents.** One SQLite database, shared by every
agent I work with through MCP, so that whichever agent I'm talking to, it knows me like the
same long-time partner.

> Python · MCP (streamable HTTP) · Claude Code and Codex hooks · SQLite (FTS + vectors) ·
> Qwen3-Embedding · pywebview desktop UI

---

## Design

A memory should travel across clients while keeping its provenance, visibility
and history. Clients use scoped tools. The owner reviews deletion requests and
controls sensitive changes. Read the [system diagram](docs/architecture.md),
[historical measurements](CURRENT_VERSION.md#historical-benchmarks) and
[limitations](CURRENT_VERSION.md#limits).

## Where everything is

| Area | What it does | Its map |
|---|---|---|
| `memory_system/` | Portable memory store (MIT, standard library only). Change it only through a reviewed design | [Map](memory_system/README.md) (+ `memory_system/INTEGRATION.md`) |
| `amber_memory/` | The host around the store: paths, settings, identity, guards, embedders, and the sub-areas below | [Host map](amber_memory/README.md) |
| `amber_memory/server/` | The always-on memory server: MCP tools, prompt and session-end hooks | [Map](amber_memory/server/README.md) (+ `amber_memory/server/CONNECT.md`: how apps connect) |
| `amber_memory/writer/` | Writing memories: never-store, rules, inbox, after-session reviewer | [Map](amber_memory/writer/README.md) |
| `amber_memory/cli/` | Owner console commands (`python -m amber_memory ...`) | [Map](amber_memory/cli/README.md) |
| `amber_memory/owner/` | Owner actions shared by the console and the window | [Map](amber_memory/owner/README.md) |
| `amber_memory/ui/` | The Control UI window and the Librarian (page files in `amber_memory/ui/static/`) | [Map](amber_memory/ui/README.md) |
| `amber_memory/embedders/`, `amber_memory/bench/` | Meaning-search models; evaluations | [Models](amber_memory/embedders/README.md), [benchmarks](amber_memory/bench/README.md) |
| `scripts/` | Set-up, autostart, hook client, desktop icon | [Map](scripts/README.md) |
| `tests/` | One test file per concern | [Map](tests/README.md) |
| `design/` | Plan, approved design, milestone records, settled topics (the *why*) | [Map](design/README.md) |
| `docs/` | Architecture, operations, testing, [Work](docs/design/work-v1.md) and decision records | [Map](docs/README.md) |
| `教学笔记/` | Chinese notes for the owner, one per topic or milestone | [Map](教学笔记/README.md) |
| `tools/` | Repository checks | [tools](tools/README.md) |
| `templates/` | Module, design and decision templates | [templates](templates/README.md) |
| `.claude/` | Stop hook and handoff | [settings](.claude/settings.json), [skill](.claude/skills/handoff/SKILL.md) |

## Project documents

- [AGENTS.md](AGENTS.md) holds shared rules. [CLAUDE.md](CLAUDE.md) imports them.
- [CURRENT_VERSION.md](CURRENT_VERSION.md) records capabilities, evidence and limits.
- [CURRENT_WORKING_STATUS.md](CURRENT_WORKING_STATUS.md) is the session handoff.
- [Architecture](docs/architecture.md) · [Setup](docs/operations.md) · [Testing](docs/testing.md)
- [requirements.txt](requirements.txt) lists dependencies. [LICENSE](LICENSE) covers the project.
