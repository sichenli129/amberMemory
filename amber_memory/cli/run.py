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
*_commands.py mixins (what each command does), run.py (parsing, the
typed-code gate, main).
"""

import argparse
import sys
from typing import Optional, TextIO

from memory_system import MemorySystemError
from memory_system.lifecycle.launch import START_OVER_CONFIRMATION

from .commands import _Cli
from ..embedders import PRESETS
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


def _parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="python -m amber_memory",
                                description="Owner commands for amber memory.")
    sub = p.add_subparsers(dest="command", required=True)
    sub.add_parser("status", help="show the state of everything")
    sub.add_parser("init", help="create the database (once, ever)")
    sub.add_parser("health", help="deep check-up")
    sub.add_parser("check-ids", help="read-only: rows that break the identifier rules")
    b = sub.add_parser("backup", help="verified backup (never deletes old ones)")
    b.add_argument("--label", default="manual")
    sub.add_parser("backups", help="list backups")
    pr = sub.add_parser("prune-backups", help="delete all but the newest N backups")
    pr.add_argument("--keep", type=int, required=True)
    sub.add_parser("enable", help="turn the switch ON")
    sub.add_parser("disable", help="turn the switch OFF")
    m = sub.add_parser("memories", help="structured list (not search)")
    m.add_argument("--all", action="store_true", help="include hidden records")
    m.add_argument("--limit", type=int, default=200)
    se = sub.add_parser("search", help="read-only: bilingual full-text search")
    se.add_argument("query")
    se.add_argument("--as", dest="as_agent", default=None,
                    help="show only what this agent would find")
    se.add_argument("--any", dest="mode", action="store_const", const="any",
                    default="all", help="match any word instead of all words")
    se.add_argument("--history", action="store_true", help="include older versions")
    se.add_argument("--limit", type=int, default=20)
    sub.add_parser("embedder", help="read-only: chosen embedder and vector coverage")
    eu = sub.add_parser("embedder-use", help="choose the embedder (where text goes)")
    eu.add_argument("preset", choices=sorted(PRESETS))
    eu.add_argument("--base-url", default=None,
                    help="a different https endpoint for the same API")
    sub.add_parser("embedder-download", help="download the chosen local model once")
    em = sub.add_parser("embed", help="create vectors for memories that lack one")
    em.add_argument("--limit", type=int, default=None)
    vs = sub.add_parser("vsearch", help="read-only: meaning (vector) search")
    vs.add_argument("query")
    vs.add_argument("--as", dest="as_agent", default=None,
                    help="show only what this agent would find")
    vs.add_argument("--history", action="store_true", help="include older versions")
    vs.add_argument("--limit", type=int, default=10)
    vs.add_argument("--min-score", type=float, default=None)
    de = sub.add_parser("drop-embeddings", help="delete every vector of one embedder key")
    de.add_argument("key")
    rc = sub.add_parser("recall", help="read-only: what recall would give an agent "
                                       "for one message")
    rc.add_argument("message")
    rc.add_argument("--as", dest="as_agent", required=True,
                    help="the agent id that is asking")
    rc.add_argument("--now", default=None,
                    help="pretend it is this moment (ISO time with timezone)")
    rc.add_argument("--budget", type=int, default=600, help="token budget")
    rc.add_argument("--max", type=int, default=8, help="most memories to return")
    rc.add_argument("--min-score", type=float, default=None)
    ad = sub.add_parser("add", help="write memories by hand (owner authority)")
    ad.add_argument("text", nargs="?", default=None)
    ad.add_argument("--file", default=None,
                    help="a notes file: one memory per line, optional [YYYY-MM-DD] first")
    ad.add_argument("--private-to", dest="private_to", default=None,
                    help="make it this agent's private memory (default: shared)")
    ad.add_argument("--event", default=None, help="the day it happened, YYYY-MM-DD")
    cr = sub.add_parser("auto-recall", help="recall on every message")
    cr.add_argument("mode", choices=["off", "shadow", "on"])
    tz = sub.add_parser("timezone", help="the owner's timezone for recall")
    tz.add_argument("value", help="auto, a name such as Asia/Singapore, or +08:00")
    rl = sub.add_parser("recall-log", help="read-only: recall for recent messages")
    rl.add_argument("--limit", type=int, default=20)
    po = sub.add_parser("project-off", help="no auto-recall in this folder and below")
    po.add_argument("path")
    pn = sub.add_parser("project-on", help="auto-recall again in this folder")
    pn.add_argument("path")
    tn = sub.add_parser("token-new", help="a new token for an app (replaces its old one)")
    tn.add_argument("agent_id")
    tr = sub.add_parser("token-revoke", help="remove an app's token")
    tr.add_argument("agent_id")
    sub.add_parser("tokens", help="read-only: which apps have a token (no secrets)")
    sub.add_parser("server-status", help="read-only: is the memory server running")
    sub.add_parser("inbox", help="read-only: proposed memories waiting for you")
    ap = sub.add_parser("approve-proposal", help="save a proposed memory")
    ap.add_argument("proposal_id")
    rp = sub.add_parser("reject-proposal", help="drop a proposed memory")
    rp.add_argument("proposal_id")
    rv = sub.add_parser("reviewer", help="the after-session reviewer")
    rv.add_argument("state", choices=["on", "off"])
    rm = sub.add_parser("reviewer-model", help="which model the reviewer uses")
    rm.add_argument("name")
    sl = sub.add_parser("server-log", help="read-only: the end of the server log")
    sl.add_argument("--lines", type=int, default=40)
    sp = sub.add_parser("supersessions", help="read-only: agents' recent supersessions")
    sp.add_argument("--limit", type=int, default=20)
    r = sub.add_parser("requests", help="agents' deletion requests")
    r.add_argument("--status", default="pending",
                   choices=["pending", "approved", "rejected", "stale", "withdrawn", "all"])
    a = sub.add_parser("approve", help="approve a deletion request")
    a.add_argument("request_id")
    a.add_argument("--reason", required=True)
    rj = sub.add_parser("reject", help="reject a deletion request")
    rj.add_argument("request_id")
    rj.add_argument("--reason", default=None)
    ra = sub.add_parser("reject-agent", help="reject all pending requests of one agent")
    ra.add_argument("agent_id")
    ra.add_argument("--reason", default=None)
    sub.add_parser("upgrade", help="apply reviewed schema upgrades (backs up first)")
    so = sub.add_parser("start-over", help="archive everything for a fresh init")
    so.add_argument("--confirm", required=True,
                    help=f'must be exactly "{START_OVER_CONFIRMATION}"')
    return p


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
    args = _parser().parse_args(argv)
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
