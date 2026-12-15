"""Checking the Librarian's window suggestions (level B): a setting, deciding an
inbox proposal or a deletion request, a backup, or opening a page.

Each one becomes a card the owner clicks; the click runs the window's normal
action with its normal preview or confirmation (static/js/librarian_cards.js).
Nothing here changes anything. A suggestion naming a proposal or request the
model was not shown, an unknown setting, a value the setting would refuse, or
no change at all is dropped."""

from ... import settings
from ...owner_time import normalize_timezone
from ...writer import never_store

KINDS = ("setting", "approve_proposal", "reject_proposal", "decide_request", "backup",
         "open_page")
PAGES = ("overview", "inbox", "memories", "work", "librarian", "records", "settings")
MAX_WHY = 300
MAX_FOLDER = 1000


def check(item: dict, snapshot):
    """The card for one window suggestion, or None when it is dropped."""
    kind = item.get("kind")
    why = item.get("why")
    card = {"kind": kind,
            "why": never_store.mask(why.strip())[:MAX_WHY] if isinstance(why, str) else ""}
    if kind == "setting":
        return _setting(card, item, snapshot)
    if kind in ("approve_proposal", "reject_proposal"):
        return _named(card, item.get("proposal"), snapshot.proposals, snapshot, "proposal_id")
    if kind == "decide_request":
        return _named(card, item.get("request"), snapshot.requests, snapshot, "request_id")
    if kind == "backup":
        return card
    if kind == "open_page":
        page = item.get("page")
        return dict(card, page=page) if page in PAGES else None
    return None


def _named(card, name, names: dict, snapshot, key):
    if not isinstance(name, str) or name not in names or not names[name]:
        return None
    return dict(card, **{key: names[name], "text": snapshot.texts.get(name, "")})


def _setting(card, item, snapshot):
    name, value = item.get("name"), item.get("value")
    folders = str(name).startswith("project_off")
    current = snapshot.settings.get("project_off" if folders else name)
    try:
        value = _valid(name, value, current)
    except (ValueError, TypeError):
        return None
    if value is None:
        return None
    return dict(card, name=name, value=value, current=None if folders else current)


def _valid(name, value, current):
    """The value the window would store, or None for no change; ValueError when
    the window would refuse it (same rules as status_api.set_setting)."""
    if name in ("enabled", "reviewer"):
        if not isinstance(value, bool):
            raise ValueError
        return None if value == current else value
    if name == "auto_recall":
        if value not in settings.RECALL_MODES:
            raise ValueError
        return None if value == current else value
    if name == "reviewer_model":
        if not isinstance(value, str) or not settings.valid_extraction_model(value):
            raise ValueError
        return None if value.strip() == current else value.strip()
    if name == "timezone":
        value = normalize_timezone(str(value))
        return None if value == current else value
    if name in ("project_off_add", "project_off_remove"):
        if not isinstance(value, str) or not value.strip() or len(value) > MAX_FOLDER:
            raise ValueError
        folders = current or []
        listed = value.strip() in folders
        if (name == "project_off_add") == listed:
            return None                      # already off / not in the list
        return value.strip()
    raise ValueError
