# MemoryStore

Owns transactional reads and writes, provenance and audit history.

## Contract and safeguards

Open MemoryStore through its context manager. Provide an actor and use scoped views. Mutations must roll back together on failure. See [read](read/README.md), [write](write/README.md), [search](search/README.md) and [delete](delete/README.md).

## Navigation

[Package entry point](__init__.py) · [Tests](../../memory_system/tests/README.md) · [Architecture](../../docs/architecture.md)
