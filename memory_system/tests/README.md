# Portable store tests

Use the standard library with temporary databases. The host suite loads this
package through [boundary tests](../../tests/test_boundaries.py). Run it alone
with `python -m unittest discover -s memory_system/tests -t .`.

- [Lifecycle](lifecycle/) covers backups, startup and upgrades.
- [Schema](schema/) covers database shape and migrations.
- [Store](store/) covers scoped access, transactions, search and deletion.
- [Retrieval](retrieval/) covers routing, ranking, time and rendering.
