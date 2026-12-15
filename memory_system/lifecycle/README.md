# Database lifecycle

Owns initialization, launch health, backups and migration sequencing.

## Contract and safeguards

Use exported lifecycle entry points. Inspect health before opening the store. Stop on incompatible versions and preserve recovery copies.

## Navigation

[Package entry point](__init__.py) · [Tests](../../memory_system/tests/README.md) · [Architecture](../../docs/architecture.md)
