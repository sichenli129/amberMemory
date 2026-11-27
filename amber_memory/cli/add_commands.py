"""The owner's `add` command, mixed into commands._Cli.

    add "TEXT" [--private-to AGENT] [--event YYYY-MM-DD]
    add --file NOTES.txt [--private-to AGENT]

Until the write tools exist (milestone M3), this is the only way real memories
get into the database: the owner types them. Each memory is written with
owner authority, with its own evidence source (a hand-written note), as a
plain fact about the owner:

- shared by default (every agent may recall it); `--private-to claude-code`
  makes it that agent's private memory;
- `--event 2026-11-09` records a dated event (a calendar day) instead of a
  standing fact.

A notes file holds one memory per line; empty lines and lines starting with
`#` are skipped; a line may start with `[2026-11-09]` to make it a dated
event. A text that already exists as a current memory is skipped.

The full preview is shown on the console window and needs the typed code.
Nothing is embedded here: run `embed` afterwards so meaning search finds the
new memories. Like every command here, never expose it to an LLM.
"""

import re
from datetime import date

from ..identity import cli_owner_actor
from ..owner import notes as notes_action
from .console import _short, new_code

MAX_NOTES = 200
_DATED = re.compile(r"\[(\d{4}-\d{2}-\d{2})\]\s*(.*)")


def _day(text: str) -> str:
    """A valid calendar day as YYYY-MM-DD, or ValueError."""
    return date.fromisoformat(text).isoformat()


def read_notes(path: str) -> list:
    """[(text, event day or None)] from a notes file; ValueError when unusable."""
    notes = []
    with open(path, encoding="utf-8-sig") as fh:
        for number, raw in enumerate(fh, 1):
            line = raw.strip()
            if not line or line.startswith("#"):
                continue
            day, match = None, _DATED.fullmatch(line)
            if match:
                try:
                    day = _day(match.group(1))
                except ValueError:
                    raise ValueError(f"line {number}: {match.group(1)} is not a date")
                line = match.group(2).strip()
                if not line:
                    raise ValueError(f"line {number}: a date with no text")
            notes.append((line, day))
    if len(notes) > MAX_NOTES:
        raise ValueError(f"{len(notes)} notes; at most {MAX_NOTES} per file")
    return notes


class AddCommands:
    """Methods of _Cli; self.say / self.confirm / self.open_store come from it."""

    def add(self, args) -> int:
        try:
            if bool(args.text) == bool(args.file):
                raise ValueError('give either "TEXT" or --file PATH')
            if args.file:
                if args.event:
                    raise ValueError("--event goes with one TEXT; in a file, start "
                                     "the line with [YYYY-MM-DD]")
                notes = read_notes(args.file)
            else:
                notes = [(args.text.strip(), _day(args.event) if args.event else None)]
            notes_action.check_private_to(args.private_to)
        except (ValueError, OSError) as exc:
            self.say(f"Cannot add: {exc}")
            return 1
        store = self.open_store()
        if store is None:
            return 1
        scope = f"private to {args.private_to}" if args.private_to else "shared"
        with store:
            fresh, skipped = notes_action.fresh_notes(store, notes)
            if not fresh:
                self.say("Nothing to add: every text is empty or already a memory.")
                return 0
            self.say(f"About to add {len(fresh)} memory(ies), {scope}:")
            for text, day in fresh:
                self.say(f"    {'[' + day + '] ' if day else ''}{_short(text, 100)}")
            if skipped:
                self.say(f"({skipped} skipped: empty or already a memory.)")
            if not self.confirm(new_code()):
                self.say("Cancelled. Nothing changed.")
                return 1
            notes_action.add_notes(store, cli_owner_actor(), fresh,
                                   private_to=args.private_to, channel="cli")
        self.say(f"Added {len(fresh)} memory(ies). Run `embed` so meaning search "
                 "can find them.")
        return 0
