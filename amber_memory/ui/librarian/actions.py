"""Checking what the Librarian's model suggested. Every suggestion is only a
suggestion: "add" and "replace" become inbox proposals, "delete" a card the
owner can click into the normal delete preview, and window suggestions
(window_actions.py) cards for the window's normal actions. Anything malformed,
secret-shaped, or naming a memory the model was not shown is dropped."""

from ...writer import never_store, rules
from . import window_actions

MAX_ACTIONS = 5
MAX_WHY = 300


def checked(raw_actions, context, snapshot=None) -> list:
    """[{kind, text?, event_date?, memory_id?, memory_text?, why?, ...}] that passed."""
    out = []
    if not isinstance(raw_actions, list):
        return out
    for item in raw_actions[:MAX_ACTIONS]:
        if not isinstance(item, dict):
            continue
        kind = item.get("kind")
        if kind in window_actions.KINDS:
            card = window_actions.check(item, snapshot) if snapshot is not None else None
            if card is not None:
                out.append(card)
            continue
        action = {"kind": kind}
        if kind in ("replace", "delete"):
            name = item.get("memory")
            if not isinstance(name, str) or name not in context.ids:
                continue
            action.update(memory_id=context.ids[name], memory_text=context.texts[name])
        if kind in ("add", "replace"):
            try:
                action["text"] = rules.clean_text(item.get("text"))
                action["event_date"] = rules.valid_day(item.get("event_date"))
            except (ValueError, TypeError):
                continue
            if never_store.scan(action["text"]):
                continue
            if kind == "replace" and action["text"] == action["memory_text"]:
                continue
        elif kind == "delete":
            why = item.get("why")
            action["why"] = never_store.mask(why.strip())[:MAX_WHY] if isinstance(why, str) else ""
        else:
            continue
        out.append(action)
    return out
