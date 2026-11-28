"""The Librarian: a chat about the owner's memory, and importing a text file.

It runs the extraction model chosen in settings (`claude -p` on the owner's
sign-in by default, isolated exactly like the reviewer: writer/extractors.py)
and it can only SUGGEST. Its additions and replacements go to the inbox as
proposals (proposed_by "librarian"); its deletions and window suggestions
(window_actions.py) come back as cards the owner clicks into the window's
normal previews. Nothing here writes a memory or changes a setting.

The chat lives in RAM only (MAX_TURNS), never on disk. What goes to the
model's company: the manual (manual.py), a read-only snapshot of the window
(snapshot.py: settings, counts, inbox, deletion requests, recent recall log),
the memories visible to the agent "librarian" (context.py), this chat, and an
imported file's text.
"""

import threading

from memory_system import MemoryStore

from ... import settings
from ...owner import OwnerActionError
from ...owner_time import owner_now
from ...server.sessions import normalize
from ...writer import extractors, never_store, rules
from ...writer.inbox import Inbox, InboxFull
from . import actions as action_rules
from . import context as memory_context
from . import lenient_json, prompts
from . import snapshot as window_snapshot
from .manual import MANUAL

PROPOSER = "librarian"
MAX_TURNS = 20
MAX_MESSAGE_CHARS = 4_000
MAX_FILE_BYTES = 300_000
PART_CHARS = 12_000
MAX_PARTS = 10
MAX_PER_PART = 8


class Librarian:
    def __init__(self, paths, extractor=None):
        self._paths = paths
        self._extractor = extractor            # None: chosen from settings per call
        self._history = []                     # [(role, text)], RAM only
        self._lock = threading.Lock()          # one model call at a time

    def _extract(self):
        return self._extractor or extractors.for_settings(
            self._paths, settings.extraction_model(self._paths))

    def _ask(self, stdin: str) -> dict:
        try:
            reply = self._extract()(prompts.SYSTEM, stdin, framed=True)
        except extractors.ExtractorError as exc:
            raise OwnerActionError(f"The Librarian's model is not available: {exc}.")
        except Exception as exc:
            raise OwnerActionError(f"The Librarian's model failed ({type(exc).__name__}).")
        data = lenient_json.parse(reply)
        if not isinstance(data, dict):
            raise OwnerActionError("The Librarian's answer could not be read; try again.")
        return data

    def clear(self) -> None:
        with self._lock:
            self._history = []

    def chat(self, message: str, window: dict = None) -> dict:
        """One chat turn. ``window``: the raw read-only snapshot (snapshot.py)."""
        if not isinstance(message, str) or not message.strip():
            raise OwnerActionError("Write a message first.")
        message = message.strip()[:MAX_MESSAGE_CHARS]
        with self._lock:
            with MemoryStore(self._paths.database) as store:
                context = memory_context.build(store, message)
            snap = window_snapshot.build(window or {})
            task = prompts.CHAT_TASK.format(today=owner_now(self._paths).date().isoformat(),
                                            limit=action_rules.MAX_ACTIONS)
            data = self._ask(prompts.chat_input(context.block(), self._history, message, task,
                                                manual=MANUAL, window=snap.block()))
            reply = data.get("reply") if isinstance(data.get("reply"), str) else ""
            suggested = action_rules.checked(data.get("actions"), context, snap)
            self._history = (self._history + [("owner", message), ("librarian", reply)])[-MAX_TURNS:]
        return {"reply": reply, "actions": self._cards(suggested, context, message),
                "shown_memories": len(context.lines), "left_out": context.left_out}

    def _cards(self, suggested, context, message) -> list:
        """Additions and replacements go to the inbox; every other card is
        returned as it is for the owner to click."""
        cards = []
        for action in suggested:
            if action["kind"] not in ("add", "replace"):
                cards.append(action)
                continue
            if action["text"] in context.texts.values():
                continue                           # already a memory, word for word
            try:
                action["proposal_id"] = Inbox(self._paths).add(
                    proposed_by=PROPOSER, text=action["text"], reason="librarian",
                    evidence=never_store.mask(message)[:rules.MAX_EVIDENCE_CHARS],
                    event_date=action["event_date"],
                    replaces_id=action.get("memory_id"))
            except InboxFull:
                action["error"] = "The inbox already holds 50 Librarian proposals."
            cards.append(action)
        return cards

    def import_text(self, text: str, name: str) -> dict:
        """Proposals from a text file the owner chose; each must quote the file."""
        parts = [text[i:i + PART_CHARS] for i in range(0, len(text), PART_CHARS)]
        if not text.strip():
            raise OwnerActionError("The file is empty.")
        if len(parts) > MAX_PARTS:
            raise OwnerActionError(f"The file is too long: at most "
                                   f"{MAX_PARTS * PART_CHARS:,} characters per import.")
        whole = normalize(text)
        added, dropped = 0, 0
        with self._lock:
            with MemoryStore(self._paths.database) as store:
                context = memory_context.build(store, "")
            today = owner_now(self._paths).date().isoformat()
            for number, part in enumerate(parts, 1):
                task = prompts.IMPORT_TASK.format(today=today, part=f"{number}/{len(parts)}",
                                                  name=_safe_name(name), limit=MAX_PER_PART)
                data = self._ask(prompts.import_input(context.block(), part, task))
                items = data.get("memories") if isinstance(data.get("memories"), list) else []
                for item in items[:MAX_PER_PART]:
                    kept = self._keep_imported(item, whole, context)
                    added += kept
                    dropped += 0 if kept else 1
        return {"proposals": added, "dropped": dropped, "parts": len(parts)}

    def _keep_imported(self, item, whole: str, context) -> int:
        if not isinstance(item, dict):
            return 0
        try:
            text = rules.clean_text(item.get("text"))
            day = rules.valid_day(item.get("event_date"))
        except (ValueError, TypeError):
            return 0
        quote = item.get("quote")
        if never_store.scan(text) or not isinstance(quote, str) or len(normalize(quote)) < 4 \
                or normalize(quote) not in whole or never_store.scan(quote) \
                or text in context.texts.values():
            return 0
        try:
            Inbox(self._paths).add(proposed_by=PROPOSER, text=text, reason="import",
                                   evidence=quote.strip()[:rules.MAX_EVIDENCE_CHARS],
                                   event_date=day)
        except InboxFull:
            return 0
        return 1


def _safe_name(name) -> str:
    name = str(name or "file")
    return "".join(ch for ch in name if ch.isprintable() and ch not in '"\\')[:80]


def read_text_file(path: str) -> str:
    """The text of a .txt/.md file: UTF-8 (with or without BOM), else GB18030
    (Chinese Windows Notepad's older default)."""
    with open(path, "rb") as fh:
        raw = fh.read(MAX_FILE_BYTES + 1)
    if len(raw) > MAX_FILE_BYTES:
        raise OwnerActionError(f"The file is larger than {MAX_FILE_BYTES // 1000} KB.")
    for encoding in ("utf-8-sig", "gb18030"):
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            continue
    raise OwnerActionError("The file is not readable text (UTF-8 or GB18030).")
