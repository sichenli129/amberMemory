"""Read-mostly records in the Control UI (mixed into backend.Backend): the
recall log, the backups, and the server log's end."""

import os

from memory_system import backup_database, list_backups

from .. import recall_log

MAX_LOG = 200


class RecordsApi:
    def recall_log(self, limit=50) -> list:
        entries = recall_log.read_last(self._paths, max(1, min(int(limit), MAX_LOG)))
        store = self._store() if self._healthy() else None
        try:
            if store is not None:
                store.open()
            rows = []
            for e in reversed(entries):
                memories = []
                for m in e.get("memories") or []:
                    memory_id = m.get("id") if isinstance(m.get("id"), str) else None
                    memories.append({"id": memory_id, "why": m.get("why"),
                                     "score": m.get("score"),
                                     "text": _text(store, memory_id)})
                rows.append({"at": e.get("at"), "agent": e.get("agent"),
                             "mode": e.get("mode"), "outcome": e.get("outcome"),
                             "route": e.get("route"), "detail": e.get("detail"),
                             "tokens": e.get("tokens"), "ms": e.get("ms"),
                             "memories": memories})
            return rows
        finally:
            if store is not None:
                store.close()

    def list_backups(self) -> list:
        found = list_backups(self._paths.backups, self._paths.database)
        return [{"created_at": b.created_at, "label": b.label, "size": b.size_bytes,
                 "file": b.file_name} for b in reversed(found)]

    def backup_now(self) -> dict:
        self._require_healthy()
        info = backup_database(self._paths.database, self._paths.backups, label="control-ui")
        return {"file": os.path.basename(info.path)}

    def server_log(self, lines=80) -> list:
        path = os.path.join(self._paths.logs, "server.log")
        try:
            with open(path, encoding="utf-8", errors="replace") as fh:
                return [line.rstrip("\n") for line in fh.readlines()[-max(1, min(int(lines), 500)):]]
        except OSError:
            return []


def _text(store, memory_id):
    if store is None or memory_id is None:
        return None
    try:
        return store.get_memory(memory_id, include_hidden=True).text
    except Exception:
        return None
