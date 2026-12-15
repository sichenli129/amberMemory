# Local memory service

Owns loopback MCP, prompt hooks, transient sessions and the worker queue.

## Contract and safeguards

Authenticate each app before accessing scoped views. Hook failures yield empty context. See [client setup](CONNECT.md) and [rollback](../../docs/operations.md).

## Navigation

[Package entry point](__init__.py) · [Tests](../../tests/README.md) · [Architecture](../../docs/architecture.md)

[work_tools.py](work_tools.py) registers five project operations. See [Work](../../docs/design/work-v1.md).
