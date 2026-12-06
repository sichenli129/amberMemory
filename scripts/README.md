# scripts/ — map

Small programs the owner runs once (set-up, icons) and the hook Claude Code runs.
None is imported by `amber_memory/`.

| File | What |
|---|---|
| `hook_client.py` | Claude Code's prompt and session-end hook: forwards the message to the memory server (standard library only) |
| `setup_claude_code.py` | Connects Claude Code to the server: MCP entry, hooks, app token (owner runs it) |
| `desktop_bridge.py` | Claude Desktop chat's local MCP server: relays stdio JSON-RPC to the server's `/mcp` with the app token (standard library only) |
| `setup_claude_desktop.py` | Connects Claude Desktop chat: app token, `amber` entry in `claude_desktop_config.json` (owner runs it) |
| `desktop_preferences_snippet.md` | Optional text for Claude Desktop's personal preferences: when to use the memory tools |
| `install_autostart.ps1` | Starts the memory server at Windows logon (Task Scheduler); `-Remove` undoes it |
| `claude_md_snippet.md` | The "amber memory" section for the owner's global `~/.claude/CLAUDE.md` |
| `desktop_shortcut.py` | The desktop icon that opens the Control UI; `--remove` deletes it |
| `draw_icon.py` | Draws `amber_memory/ui/amber.ico` (needs Pillow; only to change the design) |

Tests: `tests/test_setup_script.py`, `tests/test_setup_desktop_script.py`,
`tests/test_desktop_bridge.py`, `tests/test_desktop_shortcut.py`.
