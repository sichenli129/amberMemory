"""The owner's amber memory command line.

    python -m amber_memory status        what state is everything in?
    python -m amber_memory init          create the database (once, ever)
    python -m amber_memory health        deep check-up
    python -m amber_memory check-ids     read-only: ids that break the id rules
    python -m amber_memory backup        verified backup (never deletes old ones)
    python -m amber_memory backups       list backups
    python -m amber_memory prune-backups --keep N
    python -m amber_memory enable | disable
    python -m amber_memory memories      structured list (not search)
    python -m amber_memory search "QUERY" [--as AGENT] [--any] [--history]
    python -m amber_memory embedder      chosen embedder + vector coverage
    python -m amber_memory embedder-use PRESET [--base-url URL]
    python -m amber_memory embedder-download   (local presets; one-time)
    python -m amber_memory embed [--limit N]   create missing vectors
    python -m amber_memory vsearch "QUERY" [--as AGENT] [--history] [--min-score X]
    python -m amber_memory drop-embeddings KEY
    python -m amber_memory recall "MESSAGE" --as AGENT   what a message would get
    python -m amber_memory add "TEXT" [--private-to AGENT] [--event DATE] | --file PATH
    python -m amber_memory auto-recall off|shadow|on   recall on every message
    python -m amber_memory timezone auto|Asia/Singapore|+08:00
    python -m amber_memory recall-log    what recall did for recent messages
    python -m amber_memory project-off PATH | project-on PATH   per-project auto-recall
    python -m amber_memory token-new AGENT | token-revoke AGENT | tokens
    python -m amber_memory server-status is the memory server running
    python -m amber_memory inbox | approve-proposal ID | reject-proposal ID
    python -m amber_memory reviewer on|off   the after-session reviewer
    python -m amber_memory reviewer-model NAME | server-log [--lines N]
    python -m amber_memory requests      agents' deletion requests
    python -m amber_memory supersessions agents' recent supersessions (review)
    python -m amber_memory approve REQUEST_ID --reason "..."
    python -m amber_memory reject REQUEST_ID
    python -m amber_memory reject-agent AGENT_ID
    python -m amber_memory upgrade       apply reviewed schema upgrades
    python -m amber_memory start-over --confirm "START OVER"

Every command here acts with owner authority because the owner typed it at
this PC. This module must never be exposed to an LLM as a tool. Commands that
change data show their full preview on the console window itself (CONOUT$ on
Windows, /dev/tty elsewhere) as well as stdout, then ask the owner to type a
short code shown only on that window (the request id's first 6 characters for
approve, a random 4-character code otherwise), read from the console keyboard
device, never stdin. An agent's tool cannot see that window or type on the
keyboard; without a console, or with no answer within 120 seconds, the command
refuses.

Layout: console.py (keyboard + safe printing), commands.py and the
*_commands.py mixins (what each command does), parser.py (the arguments),
run.py (the typed-code gate, main).
"""

import sys
from typing import Optional, TextIO

from memory_system import MemorySystemError

from .commands import _Cli
from .parser import build_parser
from .console import ConsoleUnavailableError, SystemConsole, new_code, read_console
from ..paths import resolve_paths

__all__ = ["ConsoleUnavailableError", "main", "read_console"]


# Commands that change data need a human typing at the console keyboard.
# Read-only commands and `backup` (which only adds a verified copy) may run
# unattended, for example from a scheduled task.
_HUMAN_ONLY = frozenset({
    "init", "prune-backups", "enable", "disable", "approve", "reject",
    "reject-agent", "upgrade", "start-over",
    # Stage 4: these choose where memory text goes, send it, or delete vectors.
    "embedder-use", "embedder-download", "embed", "drop-embeddings",
    # Writing memories by hand, and what agents may do.
    "add", "auto-recall", "timezone",
    # M2: who may call the server, and turning a project's auto-recall back on.
    # (`project-off` only turns something off, so it may run unattended.)
    "token-new", "token-revoke", "project-on",
    # M3: writing a proposal as a memory, dropping one, starting the reviewer.
    "approve-proposal", "reject-proposal", "reviewer", "reviewer-model",
})
# Commands that show their own preview and ask for their own code.
_OWN_PREVIEW = frozenset({"approve", "embed", "add", "approve-proposal"})


_DISPATCH = {
    "status": "status", "init": "init", "health": "health", "check-ids": "check_ids", "backup": "backup",
    "backups": "backups", "prune-backups": "prune", "enable": "enable",
    "disable": "disable", "memories": "memories", "search": "search", "requests": "requests", "supersessions": "supersessions",
    "approve": "approve", "reject": "reject", "reject-agent": "reject_agent",
    "upgrade": "upgrade", "start-over": "start_over",
    "embedder": "embedder", "embedder-use": "embedder_use",
    "embedder-download": "embedder_download", "embed": "embed",
    "vsearch": "vsearch", "drop-embeddings": "drop_embeddings", "recall": "recall",
    "add": "add", "auto-recall": "auto_recall", "timezone": "timezone",
    "recall-log": "recall_log",
    "project-off": "project_off", "project-on": "project_on",
    "token-new": "token_new", "token-revoke": "token_revoke", "tokens": "tokens",
    "server-status": "server_status",
    "inbox": "inbox", "approve-proposal": "approve_proposal",
    "reject-proposal": "reject_proposal", "reviewer": "reviewer",
    "reviewer-model": "reviewer_model", "server-log": "server_log",
}


def main(argv=None, *, home: Optional[str] = None, out: Optional[TextIO] = None,
         console=None) -> int:
    """Run one command. ``console`` is the owner's console window (screen and
    keyboard devices); tests substitute a fake one."""
    out = sys.stdout if out is None else out  # UTF-8 setup lives in __main__.py
    console = SystemConsole() if console is None else console
    args = build_parser().parse_args(argv)
    cli = _Cli(resolve_paths(home), out, console)
    try:
        # Turning the reviewer OFF only stops data leaving, so it may run unattended.
        turning_off = args.command == "reviewer" and args.state == "off"
        if args.command in _HUMAN_ONLY and not turning_off:
            cli.mirror = True
            if args.command not in _OWN_PREVIEW:
                # approve and embed show their own preview and ask for their own code.
                cli.say(f"About to run `{' '.join(argv or sys.argv[1:])}`, which "
                        "changes Amber memory.")
                if not cli.confirm(new_code()):
                    cli.say("Cancelled. Nothing changed.")
                    return 1
        return getattr(cli, _DISPATCH[args.command])(args)
    except ConsoleUnavailableError:
        print(f"Refused: `{args.command}` changes Amber memory and needs the owner at this "
              "PC's console window (no console, or no answer in time). Owner "
              "authority never runs unattended or from an agent's tool.", file=out)
        return 1
    except (MemorySystemError, OSError) as exc:
        print(f"Error ({type(exc).__name__}): {exc}", file=out)
        return 1
