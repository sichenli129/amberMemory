"""The Librarian's read-only view of the window right now (level A): settings,
counts, the inbox, agents' deletion requests and the recent recall log.

The Control UI's back end gathers the raw data with its own read actions
(librarian_api.py), so there is one truth; this module only shortens it into
text, and names proposals p1, p2, ... and requests r1, r2, ... so the model can
point at one without seeing (or inventing) a real id."""

from dataclasses import dataclass, field

MAX_PROPOSALS = 15
MAX_REQUESTS = 10
MAX_RECALLS = 10
MAX_TEXT = 200


@dataclass
class Snapshot:
    lines: list = field(default_factory=list)
    proposals: dict = field(default_factory=dict)   # "p2" -> proposal id
    requests: dict = field(default_factory=dict)    # "r1" -> request id
    texts: dict = field(default_factory=dict)       # "p2" / "r1" -> text shown
    settings: dict = field(default_factory=dict)    # current setting values

    def block(self) -> str:
        return "\n".join(self.lines) if self.lines else "(not available)"


def _short(text) -> str:
    text = " ".join(str(text or "").split())
    return text if len(text) <= MAX_TEXT else text[:MAX_TEXT - 1] + "…"


def build(raw: dict) -> Snapshot:
    """``raw``: {"status", "proposals", "requests", "recalls", "backups"} from the
    back end; any part may be missing."""
    snap = Snapshot()
    _state(snap, raw.get("status") or {}, raw.get("backups") or [])
    _inbox(snap, raw.get("proposals") or [])
    _requests(snap, raw.get("requests") or [])
    _recalls(snap, raw.get("recalls") or [])
    return snap


def _state(snap: Snapshot, s: dict, backups: list) -> None:
    keys = ("enabled", "auto_recall", "reviewer", "reviewer_model", "timezone", "project_off")
    snap.settings = {k: s.get(k) for k in keys}
    add = snap.lines.append
    add("STATE")
    add(f"- database: {s.get('database_state', '?')}; memory server: "
        + (f"running (memory {s.get('server_memory') or '?'})" if s.get("server_running")
           else "NOT running"))
    add(f"- main switch (enabled): {s.get('enabled')}"
        + ("; FORCED OFF by AMBER_MEMORY" if s.get("kill_switch") else "")
        + f"; agents may use amber now: {s.get('agents_may_use')}")
    add(f"- auto_recall: {s.get('auto_recall')} (in effect: {s.get('auto_recall_effective')})")
    add(f"- reviewer: {s.get('reviewer')} (in effect: {s.get('reviewer_effective')}); "
        f"reviewer_model: {s.get('reviewer_model')}")
    add(f"- timezone: {s.get('timezone')}; owner's time now: {s.get('owner_time')}")
    add(f"- folders without auto-recall: {', '.join(s.get('project_off') or []) or 'none'}")
    add(f"- apps with a token: {', '.join(s.get('apps') or []) or 'none'}")
    add(f"- current memories: {s.get('memories_current')}; inbox: {s.get('inbox')}; "
        f"pending deletion requests: {s.get('pending_requests')}")
    newest = backups[0].get("created_at") if backups else None
    add(f"- backups: {len(backups)}" + (f"; newest {newest}" if newest else ""))


def _inbox(snap: Snapshot, proposals: list) -> None:
    snap.lines.append(f"INBOX ({len(proposals)} proposals"
                      + (f", first {MAX_PROPOSALS} shown)" if len(proposals) > MAX_PROPOSALS else ")"))
    for p in proposals[:MAX_PROPOSALS]:
        name = f"p{len(snap.proposals) + 1}"
        snap.proposals[name], snap.texts[name] = p.get("id"), p.get("text") or ""
        extra = f"; replaces: {_short(p.get('replaces_text'))}" if p.get("replaces_text") else ""
        extra += f"; similar to: {_short(p.get('similar_text'))}" if p.get("similar_text") else ""
        snap.lines.append(f"[{name}] by {p.get('proposed_by')} ({p.get('reason')}): "
                          f"{_short(p.get('text'))}{extra}")


def _requests(snap: Snapshot, requests: list) -> None:
    snap.lines.append(f"DELETION REQUESTS ({len(requests)})")
    for r in requests[:MAX_REQUESTS]:
        name = f"r{len(snap.requests) + 1}"
        snap.requests[name], snap.texts[name] = r.get("id"), r.get("memory_text") or ""
        kind = "permanent" if r.get("action") == "hard_delete" else "soft"
        snap.lines.append(f"[{name}] {r.get('requested_by')} asks ({kind}): "
                          f"{_short(r.get('memory_text'))}; reason: {_short(r.get('reason'))}")


def _recalls(snap: Snapshot, recalls: list) -> None:
    snap.lines.append(f"RECALL LOG (newest {min(len(recalls), MAX_RECALLS)})")
    for e in recalls[:MAX_RECALLS]:
        given = len(e.get("memories") or [])
        snap.lines.append(f"- {e.get('at')} {e.get('agent')}: {e.get('outcome')}"
                          f" ({given} memories, {e.get('tokens') or 0} tokens, {e.get('ms')} ms)"
                          + (f"; {_short(e.get('detail'))}" if e.get("detail") else ""))
