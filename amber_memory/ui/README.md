# Control window

Hosts the desktop bridge, local assets and owner confirmation flows.

## Contract and safeguards

Use the desktop entry point. Only validated UI actions reach owner code. Closing the window leaves the separate memory service running. See [Librarian](librarian/README.md).

## Navigation

[Package entry point](__init__.py) · [Tests](../../tests/README.md) · [Architecture](../../docs/architecture.md)

[page_work.js](static/js/page_work.js) displays project history and allows corrections and archival.
