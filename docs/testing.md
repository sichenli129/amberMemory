# Verification

From the repository root use Python 3.10+ with the project dependencies.

```sh
python tools/check_docs.py
python -m unittest tests.test_code_maps tests.test_boundaries
python -m unittest discover -s tests -t .
```

The last command includes the portable store suite through load_tests.
Use temporary homes, fake providers and loopback servers. No real account
or paid API is needed. See [test map](../tests/README.md).
A passing suite does not establish live model accuracy or desktop integration.
On Windows, the simulated Claude launcher expands the Python executable and
script directory at runtime so a non-ASCII temporary path survives code-page changes.
Claude Code runs the checker on Stop. Exit 2 requests one correction.
A repeated stop with stop_hook_active set exits normally. Other clients
must run the first command explicitly. See [checker](../tools/README.md).
