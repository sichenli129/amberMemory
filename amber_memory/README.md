# Host

Resolves runtime paths, app identity and settings. The portable store owns schema and transactions.

## Contract and safeguards

Start at the CLI, server or UI entry point. Resolve the runtime home before composing adapters. Keep raw app tokens out of logs. Disable integration through owner settings.

## Navigation

[Package entry point](__init__.py) · [Tests](../tests/README.md) · [Architecture](../docs/architecture.md)

## Modules

- [bench](bench/README.md) — Runs synthetic recall, reviewer and guard experiments.
- [cli](cli/README.md) — Parses owner commands and renders results.
- [embedders](embedders/README.md) — Builds local or remote encoders from the owner selection.
- [owner](owner/README.md) — Shares preview and mutation logic between console and desktop.
- [server](server/README.md) — Owns loopback MCP, prompt hooks, transient sessions and the worker queue.
- [ui](ui/README.md) — Hosts the desktop bridge, local assets and owner confirmation flows.
- [writer](writer/README.md) — Checks evidence and sensitive text before routing agent writes and proposals.

[work.py](work.py) owns shared project snapshots, bindings and immutable deltas in work.sqlite3.
