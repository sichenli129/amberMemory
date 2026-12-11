"""The amber memory settings file: the on/off switch, the auto-recall mode, the
owner's timezone, and remote access for cloud connectors (off by default).

Three separate questions: does the database exist, is it healthy, is it
enabled? Agents (through the memory server) may use amber memory only when it
is enabled AND healthy. The owner's commands always work regardless.

- Default OFF. A missing or garbled settings file means OFF (fail closed).
- Emergency kill switch: AMBER_MEMORY=off forces OFF without editing files.
  The environment can only turn Amber memory off, never on.
- Auto-recall mode (recall on every message, design topic 3), only
  meaningful while the switch is ON: "off" (default; the prompt hook adds
  nothing), "shadow" (recall runs and is logged, nothing is added), "on"
  (recalled memories are added to the message). Anything unexpected reads as
  "off". Read tools are not affected by this mode.
- Timezone: "auto" (this PC's clock, the default), an IANA name such as
  "Asia/Singapore", or a fixed offset such as "+08:00". Validation and the
  clock itself live in owner_time.py.
"""

import json
import os
import re

from memory_system.lifecycle.launch import inspect_launch

from .paths import MemoryPaths

KILL_SWITCH_ENV = "AMBER_MEMORY"
_OFF_VALUES = {"off", "0", "false", "no", "disabled"}

RECALL_MODES = ("off", "shadow", "on")
DEFAULT_TIMEZONE = "auto"


def kill_switch_active() -> bool:
    return os.environ.get(KILL_SWITCH_ENV, "").strip().lower() in _OFF_VALUES


def _read(paths: MemoryPaths) -> dict:
    """The settings as a dict; anything unreadable is an empty dict."""
    try:
        with open(paths.settings, encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _write(paths: MemoryPaths, **changes) -> None:
    """Change some keys, keep the others (a garbled file starts again)."""
    data = _read(paths)
    data.update(changes)
    os.makedirs(paths.home, exist_ok=True)
    tmp = paths.settings + ".tmp"
    with open(tmp, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(data, fh, indent=2)
        fh.write("\n")
    os.replace(tmp, paths.settings)


# -- the switch ---------------------------------------------------------------

def stored_enabled(paths: MemoryPaths) -> bool:
    """What the settings file says; anything unexpected reads as False."""
    return _read(paths).get("enabled") is True


def is_enabled(paths: MemoryPaths) -> bool:
    return stored_enabled(paths) and not kill_switch_active()


def set_enabled(paths: MemoryPaths, enabled: bool) -> None:
    if not isinstance(enabled, bool):
        raise TypeError("enabled must be True or False")
    _write(paths, enabled=enabled)


def integration_allowed(paths: MemoryPaths) -> bool:
    """The single gate the memory server must ask: enabled AND healthy."""
    return is_enabled(paths) and inspect_launch(paths.database).is_healthy


# -- auto-recall mode -----------------------------------------------------------

def stored_auto_recall(paths: MemoryPaths) -> str:
    mode = _read(paths).get("auto_recall")
    return mode if mode in RECALL_MODES else "off"


def auto_recall_mode(paths: MemoryPaths) -> str:
    """The mode the prompt hook must obey: "off" unless the switch is ON as well."""
    return stored_auto_recall(paths) if is_enabled(paths) else "off"


def set_auto_recall(paths: MemoryPaths, mode: str) -> None:
    if mode not in RECALL_MODES:
        raise ValueError(f"auto-recall mode must be one of {', '.join(RECALL_MODES)}")
    _write(paths, auto_recall=mode)


# -- projects where auto-recall is off ------------------------------------------------

def _folder_key(path: str) -> str:
    return os.path.normcase(os.path.abspath(path)).rstrip("\\/")


def stored_project_off(paths: MemoryPaths) -> list:
    """Folders (and everything under them) where the prompt hook adds nothing."""
    value = _read(paths).get("project_off")
    return [p for p in value if isinstance(p, str) and p.strip()] if isinstance(value, list) else []


def project_is_off(paths: MemoryPaths, cwd) -> bool:
    if not isinstance(cwd, str) or not cwd.strip():
        return False
    here = _folder_key(cwd)
    for folder in stored_project_off(paths):
        key = _folder_key(folder)
        if here == key or here.startswith(key + os.sep):
            return True
    return False


def set_project_off(paths: MemoryPaths, folder: str, off: bool) -> list:
    """Add (off=True) or remove a folder; returns the new list."""
    if not isinstance(folder, str) or not folder.strip():
        raise ValueError("folder must be a path")
    key = _folder_key(folder)
    kept = [p for p in stored_project_off(paths) if _folder_key(p) != key]
    if off:
        kept.append(os.path.abspath(folder))
    _write(paths, project_off=kept)
    return kept


# -- the server's port ---------------------------------------------------------------

DEFAULT_PORT = 47330


def server_port(paths: MemoryPaths) -> int:
    value = _read(paths).get("server_port")
    if isinstance(value, int) and not isinstance(value, bool) and 1024 <= value <= 65535:
        return value
    return DEFAULT_PORT


def set_server_port(paths: MemoryPaths, port: int) -> None:
    if not isinstance(port, int) or isinstance(port, bool) or not 1024 <= port <= 65535:
        raise ValueError("port must be a number from 1024 to 65535")
    _write(paths, server_port=port)


# -- the after-session reviewer (M3) --------------------------------------------------

DEFAULT_EXTRACTION_MODEL = "claude-cli"     # the owner chose `claude -p`, 2026-11-23


def reviewer_enabled(paths: MemoryPaths) -> bool:
    """Off unless the owner turned it on (it sends session text to the extraction
    model's company); also off whenever the main switch is off."""
    return _read(paths).get("reviewer") is True and is_enabled(paths)


def stored_reviewer(paths: MemoryPaths) -> bool:
    """What the owner chose, whatever the main switch says."""
    return _read(paths).get("reviewer") is True


def set_reviewer(paths: MemoryPaths, on: bool) -> None:
    if not isinstance(on, bool):
        raise TypeError("on must be True or False")
    _write(paths, reviewer=on)


def valid_extraction_model(name) -> bool:
    """claude-cli, claude-cli:<model>, or a deepseek-* model name."""
    if not isinstance(name, str):
        return False
    name = name.strip()
    ok = name == "claude-cli" or (name.startswith("claude-cli:") and len(name) > 11)         or name.startswith("deepseek-")
    return ok and all(ch.isalnum() or ch in "-.:_" for ch in name)


def set_extraction_model(paths: MemoryPaths, name: str) -> None:
    if not isinstance(name, str) or not name.strip():
        raise ValueError("model name must be text")
    _write(paths, extraction_model=name.strip())


def extraction_model(paths: MemoryPaths) -> str:
    value = _read(paths).get("extraction_model")
    return value if isinstance(value, str) and value.strip() else DEFAULT_EXTRACTION_MODEL


# -- owner timezone ---------------------------------------------------------------

def stored_timezone(paths: MemoryPaths) -> str:
    value = _read(paths).get("timezone")
    return value if isinstance(value, str) and value.strip() else DEFAULT_TIMEZONE


def set_timezone(paths: MemoryPaths, value: str) -> None:
    """Store an already validated value (see owner_time.parse_timezone)."""
    if not isinstance(value, str) or not value.strip():
        raise ValueError("timezone must be text")
    _write(paths, timezone=value.strip())


# -- remote access for cloud connectors (Claude's custom connectors) ------------------
#
# Off unless the owner turns it on. When on, the server opens a second listener,
# still on 127.0.0.1, for a tunnel to forward to (server/remote.py). It accepts only
# Host == public_host and only the tokens of the listed agents.

DEFAULT_REMOTE_PORT = 47331
_HOST_LABEL = r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?"
_PUBLIC_HOST = re.compile(rf"^{_HOST_LABEL}(?:\.{_HOST_LABEL})+$")


def _check_remote(paths: MemoryPaths, host, port, agents) -> dict:
    """The remote-access values, validated; ValueError says what is wrong."""
    from .identity import agent_actor           # late: identity is not a settings user
    if not isinstance(host, str) or not _PUBLIC_HOST.match(host) or len(host) > 253:
        raise ValueError("public_host must be a lowercase DNS name such as amber.example.com")
    if host == "localhost" or host.endswith(".localhost") or host.replace(".", "").isdigit():
        raise ValueError("public_host must be the tunnel's public name, not a local address")
    if not isinstance(port, int) or isinstance(port, bool) or not 1024 <= port <= 65535:
        raise ValueError("port must be a number from 1024 to 65535")
    if port == server_port(paths):
        raise ValueError("the remote port must differ from the server port")
    if not isinstance(agents, list) or not agents:
        raise ValueError("agents must be a non-empty list of agent ids")
    for agent in agents:
        try:
            agent_actor(agent)
        except Exception:
            raise ValueError(f"not an agent id: {agent!r}") from None
    return {"host": host, "port": port, "agents": sorted(set(agents))}


def remote_access(paths: MemoryPaths):
    """``{"host", "port", "agents"}`` when remote access is on, else None.
    Missing, switched off or malformed reads as off (fail closed)."""
    raw = _read(paths).get("remote_access")
    if not isinstance(raw, dict) or raw.get("enabled") is not True:
        return None
    try:
        return _check_remote(paths, raw.get("public_host"),
                             raw.get("port", DEFAULT_REMOTE_PORT), raw.get("agents"))
    except ValueError:
        return None


def set_remote_access(paths: MemoryPaths, public_host: str, agents: list,
                      port: int = DEFAULT_REMOTE_PORT) -> None:
    """Turn remote access on (validated). Takes effect when the server restarts."""
    checked = _check_remote(paths, public_host, port, agents)
    _write(paths, remote_access={"enabled": True, "public_host": checked["host"],
                                 "port": checked["port"], "agents": checked["agents"]})


def disable_remote_access(paths: MemoryPaths) -> None:
    _write(paths, remote_access={"enabled": False})
