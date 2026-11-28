"""The argument parser for `python -m amber_memory`: one function per group of
commands, added in the order `--help` lists them."""

import argparse

from memory_system.lifecycle.launch import START_OVER_CONFIRMATION

from ..embedders import PRESETS


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="python -m amber_memory",
                                description="Owner commands for amber memory.")
    sub = p.add_subparsers(dest="command", required=True)
    _lifecycle(sub)
    _search(sub)
    _recall_and_add(sub)
    _server_and_inbox(sub)
    _review(sub)
    return p


def _lifecycle(sub) -> None:
    """Status, init, health, backups, the switch, the structured list."""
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


def _search(sub) -> None:
    """Full-text and meaning search, embedders, vectors."""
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


def _recall_and_add(sub) -> None:
    """Recall inspection, adding by hand, recall settings."""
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


def _server_and_inbox(sub) -> None:
    """Per-project auto-recall, tokens, server, inbox, reviewer."""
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


def _review(sub) -> None:
    """Agents' supersessions and deletion requests, upgrade, start-over."""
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
