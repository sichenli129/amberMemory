"""The usage log: one line per MCP tool call, the evidence of real use.

Every tool call (recall, timeline, remember, update_fact, forget, my_requests,
show_evidence) adds one JSON line to ``logs/usage/usage_YYYY-MM.jsonl`` inside
the runtime folder (never in a repository). The automatic prompt hook has its
own log (recall_log.py); this one covers the tools, which apps without a hook
(Claude Desktop chat) use for everything.

A line holds NO query, quote or memory text: only the time, agent, tool,
outcome, how many memories came back, the ids the answer named, and the
milliseconds taken. The outcome is read from the tool's own answer (the
answers' first words are stable: "NOT saved yet", "No stored memory", ...).

Files are kept per month and never trimmed (a line is ~150 bytes). Writing is
fail-soft: a log problem never changes or delays a tool's answer.
"""

import json
import os
import re
import threading
import time

from .owner_time import owner_now
from .paths import MemoryPaths

USAGE_DIR = "usage"
_lock = threading.Lock()
_FULL_ID = re.compile(r"\[id ([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})\]")
_SHORT_ID = re.compile(r"\(([0-9a-f]{8})\)")

# (start of the answer, outcome), first match wins; checked in order.
_OUTCOMES = (
    ("NOT saved yet", "inbox"),
    ("NOT saved", "refused"),
    ("NOT deleted: a deletion request", "requested"),
    ("NOT done", "error"),
    ("Saved", "saved"),
    ("Already stored", "duplicate"),
    ("No stored memory", "none"),
    ("No dated events", "none"),
    ("No evidence", "none"),
    ("You have no deletion requests", "none"),
    ("Waiting for the user's approval", "listed"),
    ("Meaning search failed", "degraded"),
    ("amber memory", "error"),           # switched off / not in time / unavailable
    ("Give ", "invalid"),
    ("Those are not real", "invalid"),
    ("The period must", "invalid"),
)


def usage_dir(paths: MemoryPaths) -> str:
    return os.path.join(paths.logs, USAGE_DIR)


def classify(answer) -> dict:
    """Outcome, number of memories and ids named in a tool's answer (no text)."""
    text = answer if isinstance(answer, str) else ""
    ids = _FULL_ID.findall(text)
    if ids:
        return {"outcome": "hit", "count": len(ids), "ids": ids}
    outcome = next((o for start, o in _OUTCOMES if text.startswith(start)), "other")
    found = _SHORT_ID.findall(text.split("\n", 1)[0])
    return {"outcome": outcome, "count": 0, "ids": found}


def record(paths: MemoryPaths, agent: str, tool: str, answer, started: float,
           target: str = "") -> None:
    """Add one line for a finished tool call. Never raises."""
    try:
        now = owner_now(paths)
        entry = {"at": now.isoformat(timespec="seconds"), "agent": agent, "tool": tool,
                 **classify(answer), "ms": int((time.perf_counter() - started) * 1000)}
        if isinstance(target, str) and target:
            entry["target"] = target[:36]
        line = json.dumps(entry, ensure_ascii=False, separators=(",", ":"))
        folder = usage_dir(paths)
        with _lock:
            os.makedirs(folder, exist_ok=True)
            path = os.path.join(folder, f"usage_{now:%Y-%m}.jsonl")
            with open(path, "a", encoding="utf-8", newline="\n") as fh:
                fh.write(line + "\n")
    except Exception:                          # the tool's answer must never suffer
        pass


def read_month(paths: MemoryPaths, month: str) -> list:
    """All entries of one month ("YYYY-MM"), oldest first; bad lines skipped."""
    if not re.fullmatch(r"\d{4}-\d{2}", month or ""):
        return []
    try:
        with open(os.path.join(usage_dir(paths), f"usage_{month}.jsonl"),
                  encoding="utf-8") as fh:
            lines = fh.readlines()
    except OSError:
        return []
    entries = []
    for line in lines:
        try:
            entry = json.loads(line)
        except ValueError:
            continue
        if isinstance(entry, dict):
            entries.append(entry)
    return entries
