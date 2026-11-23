"""Connect Claude Code to the amber memory server (run by the owner, not by an agent).

    python scripts/setup_claude_code.py            set up (asks before each step)
    python scripts/setup_claude_code.py --remove   undo every step (asks too)

Steps, each shown in full and applied only after you type "y":

1. a token for the app id "claude-code" (`python -m amber_memory token-new`,
   which asks for its own console code);
2. the user environment variable AMBER_MEMORY_TOKEN = that token (Windows: in
   HKCU\\Environment; the value is never printed), so Claude Code's MCP config can
   refer to it as ${AMBER_MEMORY_TOKEN} instead of storing it;
3. `claude mcp add --transport http --scope user amber http://127.0.0.1:PORT/mcp
   --header "Authorization: Bearer ${AMBER_MEMORY_TOKEN}"`;
4. in ~/.claude/settings.json (backed up first): the UserPromptSubmit hook that
   runs scripts/hook_client.py, and deny rules for the runtime folder;
5. in ~/.claude/CLAUDE.md (backed up first): the rules in claude_md_snippet.md,
   between "amber-memory" markers.

Restart Claude Code afterwards so it sees the new environment variable and
config. Nothing here starts the server (see install_autostart.ps1).
"""

import json
import os
import shutil
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)

from amber_memory import settings, tokens          # noqa: E402
from amber_memory.paths import resolve_paths        # noqa: E402

AGENT = "claude-code"
CLAUDE_HOME = os.path.join(os.path.expanduser("~"), ".claude")
USER_SETTINGS = os.path.join(CLAUDE_HOME, "settings.json")
USER_CLAUDE_MD = os.path.join(CLAUDE_HOME, "CLAUDE.md")
MARK_START, MARK_END = "<!-- amber-memory:start -->", "<!-- amber-memory:end -->"


def ask(question: str) -> bool:
    try:
        return input(f"{question} [y/N] ").strip().lower() == "y"
    except EOFError:
        return False


def backup(path: str) -> None:
    if os.path.exists(path):
        copy = f"{path}.bak-{time.strftime('%Y%m%d-%H%M%S')}"
        shutil.copy2(path, copy)
        print(f"  backed up to {copy}")


def posix(path: str) -> str:
    return path.replace("\\", "/")


def hook_command() -> str:
    # -I: ignore PYTHON* variables and the current folder, so a module planted in
    # a project cannot be imported by the hook; -S: skip site-packages (faster
    # start; the client uses only the standard library).
    return (f'"{posix(sys.executable)}" -I -S '
            f'"{posix(os.path.join(HERE, "hook_client.py"))}" {AGENT}')


def deny_rules(home: str) -> list:
    """Claude Code permission rules for the runtime folder (//c/... form on Windows)."""
    folder = posix(home)
    if len(folder) > 1 and folder[1] == ":":
        folder = "/" + folder[0].lower() + folder[2:]
    return [f"Read(/{folder}/**)", f"Edit(/{folder}/**)"]


def load_json(path: str) -> dict:
    try:
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
        return data if isinstance(data, dict) else {}
    except FileNotFoundError:
        return {}


def save_json(path: str, data: dict) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(data, fh, indent=2, ensure_ascii=False)
        fh.write("\n")
    os.replace(tmp, path)


def set_user_env(name: str, value) -> None:
    if os.name != "nt":
        print(f"  Not Windows: set {name} in your shell profile yourself.")
        return
    import ctypes
    import winreg
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment", 0, winreg.KEY_SET_VALUE) as key:
        if value is None:
            try:
                winreg.DeleteValue(key, name)
            except FileNotFoundError:
                pass
        else:
            winreg.SetValueEx(key, name, 0, winreg.REG_SZ, value)
    # Tell running programs the environment changed (new windows pick it up).
    ctypes.windll.user32.SendMessageTimeoutW(0xFFFF, 0x1A, 0, "Environment", 2, 5000, None)


def claude_cli():
    """The full path of the `claude` command, or None. On Windows npm installs it
    as claude.cmd, which cannot be started by its bare name."""
    found = shutil.which("claude")
    if not found:
        print("   The `claude` command is not on PATH; run this step yourself.")
    return found


def our_hooks() -> dict:
    """The hook entries amber memory adds: every prompt, and the end of a session
    (the latter only tells the server; the reviewer is off unless turned on)."""
    return {
        "UserPromptSubmit": {"hooks": [{"type": "command", "command": hook_command(),
                                        "timeout": 3}]},
        "SessionEnd": {"hooks": [{"type": "command",
                                  "command": hook_command() + " session-end", "timeout": 2}]},
    }


def install_hooks(data: dict, hooks: dict, rules: list) -> dict:
    """Add our hooks and deny rules to a settings dict; replace older copies of
    ours; keep everything else."""
    section = data.setdefault("hooks", {})
    for event, hook in hooks.items():
        section[event] = [e for e in section.get(event, []) if not our_hook(e)] + [hook]
    deny = data.setdefault("permissions", {}).setdefault("deny", [])
    deny.extend(r for r in rules if r not in deny)
    return data


def our_hook(entry) -> bool:
    return isinstance(entry, dict) and any(
        isinstance(h, dict) and "hook_client.py" in str(h.get("command", ""))
        for h in entry.get("hooks", []))


def setup() -> int:
    paths = resolve_paths()
    port = settings.server_port(paths)
    print(f"Runtime folder: {paths.home}   server: http://127.0.0.1:{port}/mcp\n")

    print("1. A token for the app id 'claude-code' (stored as a hash; the plain token\n"
          f"   goes to {tokens.client_token_path(paths, AGENT)}).")
    if AGENT in tokens.agents(paths) and os.path.exists(tokens.client_token_path(paths, AGENT)):
        print("   It already has one; keeping it.")
    elif ask("   Create it now?"):
        subprocess.run([sys.executable, "-m", "amber_memory", "token-new", AGENT], cwd=REPO)
    if not os.path.exists(tokens.client_token_path(paths, AGENT)):
        print("   No token, so the remaining steps cannot work. Stopping.")
        return 1
    with open(tokens.client_token_path(paths, AGENT), encoding="utf-8") as fh:
        token = fh.read().strip()

    print("\n2. User environment variable AMBER_MEMORY_TOKEN = that token (value not shown).")
    if ask("   Set it?"):
        set_user_env("AMBER_MEMORY_TOKEN", token)
        print("   Done.")

    command = ["claude", "mcp", "add", "--transport", "http", "--scope", "user", "amber",
               f"http://127.0.0.1:{port}/mcp",
               "--header", "Authorization: Bearer ${AMBER_MEMORY_TOKEN}"]
    print("\n3. Register the MCP server for all projects:\n   " + " ".join(command))
    if ask("   Run it?"):
        cli = claude_cli()
        if cli:
            result = subprocess.run([cli] + command[1:], capture_output=True, text=True)
            print("   " + (result.stdout or result.stderr).strip().replace("\n", "\n   "))

    data = load_json(USER_SETTINGS)
    rules = deny_rules(paths.home)
    hooks = our_hooks()
    print(f"\n4. In {USER_SETTINGS}:")
    for event, hook in hooks.items():
        print(f"   hooks.{event} += {json.dumps(hook)}")
    print(f"   permissions.deny += {rules}")
    if ask("   Apply?"):
        backup(USER_SETTINGS)
        install_hooks(data, hooks, rules)
        save_json(USER_SETTINGS, data)
        print("   Done.")

    with open(os.path.join(HERE, "claude_md_snippet.md"), encoding="utf-8") as fh:
        snippet = fh.read().strip()
    print(f"\n5. Add to {USER_CLAUDE_MD}, between amber-memory markers:\n")
    print("   " + snippet.replace("\n", "\n   "))
    if ask("\n   Apply?"):
        backup(USER_CLAUDE_MD)
        text = _without_block(_read(USER_CLAUDE_MD))
        block = f"{MARK_START}\n{snippet}\n{MARK_END}\n"
        with open(USER_CLAUDE_MD, "w", encoding="utf-8", newline="\n") as fh:
            fh.write((text.rstrip() + "\n\n" if text.strip() else "") + block)
        print("   Done. Fill in the 'About me' part yourself.")

    print("\nRestart Claude Code so it sees the environment variable and the new config.")
    return 0


def _read(path: str) -> str:
    try:
        with open(path, encoding="utf-8") as fh:
            return fh.read()
    except FileNotFoundError:
        return ""


def _without_block(text: str) -> str:
    start, end = text.find(MARK_START), text.find(MARK_END)
    if start == -1 or end == -1 or end < start:
        return text
    return text[:start].rstrip() + "\n" + text[end + len(MARK_END):].lstrip("\n")


def remove() -> int:
    paths = resolve_paths()
    if ask("Remove the hook and deny rules from ~/.claude/settings.json?"):
        data = load_json(USER_SETTINGS)
        backup(USER_SETTINGS)
        hooks = data.get("hooks", {})
        for event in ("UserPromptSubmit", "SessionEnd"):
            if event in hooks:
                hooks[event] = [e for e in hooks[event] if not our_hook(e)]
                if not hooks[event]:
                    del hooks[event]
        deny = data.get("permissions", {}).get("deny")
        if isinstance(deny, list):
            data["permissions"]["deny"] = [r for r in deny if r not in deny_rules(paths.home)]
        save_json(USER_SETTINGS, data)
    if ask("Remove the amber-memory block from ~/.claude/CLAUDE.md?"):
        backup(USER_CLAUDE_MD)
        with open(USER_CLAUDE_MD, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(_without_block(_read(USER_CLAUDE_MD)))
    if ask("Run `claude mcp remove amber --scope user`?"):
        cli = claude_cli()
        if cli:
            subprocess.run([cli, "mcp", "remove", "amber", "--scope", "user"])
    if ask("Remove the AMBER_MEMORY_TOKEN environment variable?"):
        set_user_env("AMBER_MEMORY_TOKEN", None)
    if ask("Revoke the claude-code token (`token-revoke`, asks for its console code)?"):
        subprocess.run([sys.executable, "-m", "amber_memory", "token-revoke", AGENT], cwd=REPO)
    return 0


if __name__ == "__main__":
    sys.exit(remove() if "--remove" in sys.argv[1:] else setup())
