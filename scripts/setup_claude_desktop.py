"""Connect Claude Desktop's chat to the amber memory server (run by the owner).

    python scripts/setup_claude_desktop.py                 set up (asks before each step)
    python scripts/setup_claude_desktop.py --remove        undo (asks too)
    python scripts/setup_claude_desktop.py --config PATH   use this config file

Steps, each shown in full and applied only after you type "y":

1. a token for the app id "claude-desktop" (`python -m amber_memory token-new`,
   which asks for its own console code); the bridge reads it from the runtime
   folder, so it is never written into Claude Desktop's config;
2. in claude_desktop_config.json (backed up first): the MCP server "amber",
   which Claude Desktop starts as `python -I -S scripts/desktop_bridge.py
   claude-desktop`; every other entry is kept.

Then quit Claude Desktop fully (also from the tray) and open it again. Chat has
no prompt hook, so memories are not added to each message: Claude uses the
`recall` and `timeline` tools when it needs them (desktop_preferences_snippet.md
is a short text for Settings > Profile that tells it when). Nothing here starts
the server (see install_autostart.ps1).
"""

import glob
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
sys.path.insert(0, HERE)

from amber_memory import settings, tokens                           # noqa: E402
from amber_memory.paths import resolve_paths                         # noqa: E402
from setup_claude_code import ask, backup, load_json, posix, save_json  # noqa: E402

AGENT = "claude-desktop"
SERVER_NAME = "amber"


def config_candidates() -> list:
    """Where Claude Desktop keeps claude_desktop_config.json on this PC. The
    Microsoft Store build keeps it inside its package folder; some builds keep it
    in a per-profile folder under LOCALAPPDATA\\Claude-Data (seen 2026-12)."""
    if os.name == "nt":
        local = os.environ.get("LOCALAPPDATA", "")
        found = [os.path.join(os.environ.get("APPDATA", ""), "Claude",
                              "claude_desktop_config.json")]
        found += glob.glob(os.path.join(local, "Packages", "Claude_*", "LocalCache",
                                        "Roaming", "Claude", "claude_desktop_config.json"))
        found += glob.glob(os.path.join(local, "Claude-Data", "*",
                                        "claude_desktop_config.json"))
    elif sys.platform == "darwin":
        found = [os.path.expanduser(
            "~/Library/Application Support/Claude/claude_desktop_config.json")]
    else:
        found = [os.path.expanduser("~/.config/Claude/claude_desktop_config.json")]
    return found


def pick_config(argv) -> str:
    """--config PATH wins; else the one file that exists; else None (unclear)."""
    if "--config" in argv:
        index = argv.index("--config")
        return argv[index + 1] if index + 1 < len(argv) else None
    existing = [p for p in config_candidates() if os.path.exists(p)]
    return existing[0] if len(existing) == 1 else None


def server_entry(python: str = None, home: str = None) -> dict:
    """The mcpServers entry. -I: ignore PYTHON* variables and the current
    folder; -S: skip site-packages (the bridge uses only the standard library).
    AMBER_MEMORY_HOME is passed on only when the owner set it."""
    entry = {"command": posix(python or sys.executable),
             "args": ["-I", "-S", posix(os.path.join(HERE, "desktop_bridge.py")), AGENT]}
    if home:
        entry["env"] = {"AMBER_MEMORY_HOME": home}
    return entry


def install_entry(data: dict, entry: dict) -> dict:
    data.setdefault("mcpServers", {})[SERVER_NAME] = entry
    return data


def remove_entry(data: dict) -> dict:
    servers = data.get("mcpServers")
    if isinstance(servers, dict):
        servers.pop(SERVER_NAME, None)
    return data


def _no_config() -> int:
    print("Claude Desktop's config file was not found (or more than one was).\n"
          "In Claude Desktop open Settings > Developer > Edit Config; it shows the\n"
          "file. Then run:  python scripts/setup_claude_desktop.py --config <that path>")
    return 1


def setup(argv) -> int:
    paths = resolve_paths()
    print(f"Runtime folder: {paths.home}   server port: {settings.server_port(paths)}\n")
    token_file = tokens.client_token_path(paths, AGENT)
    print(f"1. A token for the app id '{AGENT}' (stored as a hash; the plain token\n"
          f"   goes to {token_file}, where the bridge reads it).")
    if AGENT in tokens.agents(paths) and os.path.exists(token_file):
        print("   It already has one; keeping it.")
    elif ask("   Create it now?"):
        subprocess.run([sys.executable, "-m", "amber_memory", "token-new", AGENT], cwd=REPO)
    if not os.path.exists(token_file):
        print("   No token, so Claude Desktop could not connect. Stopping.")
        return 1

    config = pick_config(argv)
    if not config:
        return _no_config()
    entry = server_entry(home=os.environ.get("AMBER_MEMORY_HOME"))
    print(f"\n2. In {config}:\n   mcpServers.{SERVER_NAME} = {json.dumps(entry)}")
    if ask("   Apply?"):
        backup(config)
        save_json(config, install_entry(load_json(config), entry))
        print("   Done.")

    with open(os.path.join(HERE, "desktop_preferences_snippet.md"), encoding="utf-8") as fh:
        print("\nOptional: paste this into Claude Desktop > Settings > Profile >\n"
              "personal preferences, so Claude knows when to use the memory:\n")
        print("   " + fh.read().strip().replace("\n", "\n   "))
    print("\nQuit Claude Desktop fully (right-click its tray icon > Quit) and open it "
          "again.\nIn a new chat, the tools menu should list 'amber'.")
    return 0


def remove(argv) -> int:
    config = pick_config(argv)
    if config and ask(f"Remove the '{SERVER_NAME}' entry from {config}?"):
        backup(config)
        save_json(config, remove_entry(load_json(config)))
    elif not config:
        _no_config()
    if ask(f"Revoke the {AGENT} token (`token-revoke`, asks for its console code)?"):
        subprocess.run([sys.executable, "-m", "amber_memory", "token-revoke", AGENT], cwd=REPO)
    return 0


if __name__ == "__main__":
    sys.exit(remove(sys.argv[1:]) if "--remove" in sys.argv[1:] else setup(sys.argv[1:]))
