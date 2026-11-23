"""Reading a Claude Code session transcript for the after-session reviewer.

Claude Code keeps each session as JSON lines under ``~/.claude/projects/``.
Only two kinds of entry are used:

- the owner's typed messages (``type: "user"`` whose content is text, not a
  tool result, not a command echo or a meta entry);
- Claude's written replies (``type: "assistant"``, the ``text`` parts only).

Tool calls, tool outputs (file contents, command results), and system
reminders are dropped, so the reviewer never sends file contents onwards
(design 7.3). Secret-shaped text is masked before anything leaves.

The path must be a ``.jsonl`` file inside the allowed root (Claude Code's
projects folder by default): an agent holding the app token could otherwise
ask the server to read, and send to the extraction model, any file it names.
"""

import json
import os
import re
from typing import List, Optional, Tuple

from . import never_store

MAX_FILE_BYTES = 20_000_000
_REMINDER = re.compile(r"<system-reminder>.*?</system-reminder>", re.S)


def default_root() -> str:
    return os.path.join(os.path.expanduser("~"), ".claude", "projects")


def allowed_path(path, root: Optional[str] = None) -> Optional[str]:
    """The real path if it is a transcript inside ``root``, else None."""
    if not isinstance(path, str) or not path.endswith(".jsonl"):
        return None
    real = os.path.realpath(path)
    base = os.path.realpath(root or default_root())
    if os.path.commonpath([real, base]) != base or not os.path.isfile(real):
        return None
    if os.path.getsize(real) > MAX_FILE_BYTES:
        return None
    return real


def _text_of(content) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "\n".join(part.get("text", "") for part in content
                         if isinstance(part, dict) and part.get("type") == "text")
    return ""


def read_turns(path: str) -> List[Tuple[str, str]]:
    """[(role, text)] in order; role is "user" (the owner) or "assistant"."""
    turns = []
    with open(path, encoding="utf-8", errors="replace") as fh:
        for line in fh:
            try:
                entry = json.loads(line)
            except ValueError:
                continue
            if not isinstance(entry, dict) or entry.get("isMeta"):
                continue
            kind, message = entry.get("type"), entry.get("message")
            if kind not in ("user", "assistant") or not isinstance(message, dict):
                continue
            content = message.get("content")
            if kind == "user" and isinstance(content, list) and any(
                    isinstance(p, dict) and p.get("type") == "tool_result" for p in content):
                continue                                   # a tool output, not the owner
            text = _REMINDER.sub("", _text_of(content)).strip()
            if not text or text.startswith(("<command-", "<local-command", "Caveat:")):
                continue
            turns.append((kind, text))
    return turns


PART_CHARS = 30_000


def _lines(turns, assistant_chars: int, user_chars: int) -> list:
    lines = []
    for role, text in turns:
        cap = user_chars if role == "user" else assistant_chars
        short = text if len(text) <= cap else text[:cap] + " …"
        lines.append(("USER: " if role == "user" else "ASSISTANT: ") + never_store.mask(short))
    return lines


def render_parts(turns, *, part_chars: int = PART_CHARS, assistant_chars: int = 600,
                 user_chars: int = 3000) -> list:
    """The conversation as plain text for the extraction model, secrets masked,
    split at turn boundaries into parts of at most ``part_chars`` characters,
    oldest first. Every turn is in exactly one part."""
    parts, current, size = [], [], 0
    for line in _lines(turns, assistant_chars, user_chars):
        if current and size + len(line) + 2 > part_chars:
            parts.append("\n\n".join(current))
            current, size = [], 0
        current.append(line)
        size += len(line) + 2
    if current:
        parts.append("\n\n".join(current))
    return parts


def render(turns, **options) -> str:
    """The whole conversation as one text (all parts joined)."""
    return "\n\n".join(render_parts(turns, **options))
