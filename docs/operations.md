# Operations


Needs Python 3.10+ (developed on Windows). Optional extras: `mcp`, `starlette`, `uvicorn` for the
server, `pywebview` for the UI, `sentence_transformers` for local embeddings.

```bash
python -m pip install -r requirements.txt
python -m amber_memory init
python -m amber_memory.server
python scripts/setup_claude_code.py   # connect Claude Code (MCP + hooks + token)
python -m amber_memory.ui             # Control UI
```

Runtime data never lives in the repository. It goes in `C:\amberData` by default (change it
with `AMBER_MEMORY_HOME`). How other apps connect: [`amber_memory/server/CONNECT.md`](../amber_memory/server/CONNECT.md).


For first setup, initialize once. Run the UI and setup commands in separate terminals.
See [scripts](../scripts/README.md) for optional Windows logon startup and
[Codex connection](../教学笔记/18_连接Codex.md) for client setup.
To restore legacy Codex routing, create an empty legacy-codex-recall.flag
in the runtime home. Remove it to re-enable preprocessing on the next prompt.
Never commit credentials or runtime files.

## Work

See [hook setup](../amber_memory/server/CONNECT.md#work-v1). To disable reminders remove only the two Work command hooks from each client and reload. Back up work.sqlite3 separately with SQLite backup. Archive a project to end its active bindings.
