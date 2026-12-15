"""Project snapshots, immutable deltas and per-conversation bindings in work.sqlite3."""
import hashlib
import json
import re
import secrets
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

from .writer import never_store


def session_key(agent, sid):
    return hashlib.sha256(f"{agent}:{sid}".encode()).hexdigest()[:20]


def clean(text, limit):
    if not isinstance(text, str) or len(text) > limit or never_store.scan(text):
        raise ValueError(f"Unsafe or oversized field (max {limit} characters).")
    return text.strip()


def dump(data):
    return json.dumps(data, ensure_ascii=False, separators=(",", ":"))


class Work:
    def __init__(self, paths):
        self.path = Path(paths.home) / "work.sqlite3"

    def run(self, action, agent, name="", session="", rev=0, offset=0, **fields):
        with closing(sqlite3.connect(self.path, timeout=2)) as db, db:
            db.row_factory = sqlite3.Row
            db.executescript("""
                CREATE TABLE IF NOT EXISTS projects(
                    id TEXT PRIMARY KEY, name TEXT, rev INTEGER, state TEXT,
                    updated TEXT, archived INTEGER DEFAULT 0);
                CREATE TABLE IF NOT EXISTS changes(
                    id TEXT, rev INTEGER, at TEXT, agent TEXT, session TEXT,
                    delta TEXT, PRIMARY KEY(id, rev));
                CREATE TABLE IF NOT EXISTS bindings(
                    agent TEXT, session TEXT, id TEXT, seen INTEGER,
                    dirty INTEGER DEFAULT 0, PRIMARY KEY(agent, session));
            """)
            db.execute("BEGIN IMMEDIATE")
            if offset < 0:
                raise ValueError("Invalid offset")
            if action == "list":
                return [dict(r) for r in db.execute(
                    "SELECT name,rev,updated,archived FROM projects ORDER BY updated DESC,id LIMIT 20 OFFSET ?",
                    (offset,))]
            name = clean(name, 80)
            if not name:
                raise ValueError("Project name required")
            key = name.casefold()
            row = db.execute("SELECT * FROM projects WHERE id=?", (key,)).fetchone()
            if action == "create":
                if row:
                    raise ValueError("Already exists. Resume by name.")
            elif not row:
                raise ValueError("Unknown project")
            if action == "history":
                return [dict(r, delta=json.loads(r["delta"])) for r in db.execute(
                    "SELECT rev,at,agent,session,delta FROM changes WHERE id=? ORDER BY rev DESC LIMIT 5 OFFSET ?",
                    (key, offset))]
            if action in ("archive", "restore"):
                db.execute("UPDATE projects SET archived=? WHERE id=?", (action == "archive", key))
                db.execute("DELETE FROM bindings WHERE id=?", (key,))
                return True
            if row and row["archived"] and action != "view":
                raise ValueError("Archived project. Restore in Work first.")
            if action not in ("view", "owner"):
                session = session or secrets.token_hex(10)
                if not re.fullmatch("[a-f0-9]{20}", session):
                    raise ValueError("Use the Work session supplied by the hook or resume without one.")
            current = row["rev"] if row else 0
            state = json.loads(row["state"]) if row else {}
            if action in ("create", "update", "owner"):
                current = _save(db, action, agent, session, key, name, rev, current, state, fields)
            if action in ("create", "resume", "update"):
                db.execute("""INSERT INTO bindings VALUES(?,?,?,?,0)
                    ON CONFLICT(agent,session) DO UPDATE SET id=excluded.id,seen=excluded.seen,
                    dirty=CASE WHEN bindings.id=excluded.id AND ? THEN bindings.dirty ELSE 0 END""",
                           (agent, session, key, current, action == "resume"))
            if action in ("update", "owner"):
                return {"saved": current}
            last = db.execute("SELECT agent,at FROM changes WHERE id=? AND rev=?", (key,current)).fetchone()
            pending = db.execute("SELECT count(*) FROM bindings WHERE id=? AND dirty<>0", (key,)).fetchone()[0]
            return dict(name=name, rev=current, session=session, state=state,
                        archived=bool(row and row["archived"]), last=dict(last), pending_sessions=pending)

    def event(self, agent, sid, event):
        if not self.path.exists():
            return ""
        session = session_key(agent, sid)
        with closing(sqlite3.connect(self.path, timeout=0.2)) as db, db:
            args = (agent, session)
            if event == "edit":
                db.execute("UPDATE bindings SET dirty=1 WHERE agent=? AND session=?", args)
                return ""
            row = db.execute("""SELECT seen,rev,dirty FROM bindings JOIN projects USING(id)
                WHERE agent=? AND session=?""", args).fetchone()
            if not row or (event == "stop" and row[2] != 1):
                return ""
            if event == "stop":
                changed = db.execute("UPDATE bindings SET dirty=2 WHERE agent=? AND session=? AND dirty=1", args)
                if not changed.rowcount:
                    return ""
            hint = "Resume and reconcile." if row[0] != row[1] else "Call project_update once after project code/config edits only."
            if row[2] and event == "prompt":
                hint += " Check pending edits."
            return f"[Work {session} r{row[1]}] {hint}"


def _save(db, action, agent, session, key, name, rev, current, state, fields):
    if rev != current:
        raise ValueError(f"Conflict at r{current}. Resume and reconcile before retrying.")
    if action == "update" and not db.execute(
            "SELECT 1 FROM bindings WHERE agent=? AND session=? AND id=? AND seen=?",
            (agent, session, key, rev)).fetchone():
        raise ValueError("Resume in this conversation before updating.")
    limits = dict(goal=400, requirements=500, progress=400, done=320, next_step=240,
                  decisions=420, blockers=300, verified=220, refs=320)
    delta = {k: clean(v, limits[k]) for k, v in fields.items() if v is not None}
    if not delta.get("done") or not delta.get("goal", state.get("goal")):
        raise ValueError("Goal and change summary required")
    if never_store.scan(" ".join(delta.values())):
        raise ValueError("Possible secret")
    current += 1
    at = datetime.now(timezone.utc).isoformat()
    state.update(delta)
    if action == "update":
        state["verified"] = delta.get("verified", "")
    db.execute("""INSERT INTO projects(id,name,rev,state,updated) VALUES(?,?,?,?,?)
        ON CONFLICT(id) DO UPDATE SET rev=excluded.rev,state=excluded.state,
        updated=excluded.updated""", (key, name, current, dump(state), at))
    db.execute("INSERT INTO changes VALUES(?,?,?,?,?,?)",
               (key, current, at, agent, session, dump(delta)))
    return current
