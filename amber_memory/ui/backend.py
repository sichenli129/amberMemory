"""The Control UI's back end: everything the window may ask for.

Only the names in ACTIONS can be called from the page (bridge.py). Every
data-changing action runs with owner authority because a click in this
window is the owner's (identity.ui_owner_actor); the page itself shows only
this project's local files and cannot run injected script (static/index.html
sets a strict Content-Security-Policy and app.js writes text, never HTML).
"""

from memory_system import inspect_launch

from ..work import Work
from ..owner import OwnerActionError
from ..paths import MemoryPaths
from .inbox_api import InboxApi
from .librarian_api import LibrarianApi
from .memories_api import MemoriesApi
from .previews import PreviewBook
from .records_api import RecordsApi
from .status_api import StatusApi


class Backend(StatusApi, MemoriesApi, InboxApi, RecordsApi, LibrarianApi):
    ACTIONS = (
        "work_outline", "work_read", "work_chapter",
        "work_projects", "work_detail", "work_archive", "work_correct",
        "status", "get_settings", "set_setting",
        "list_memories", "search_memories", "evidence",
        "preview_add", "confirm_add", "correct_memory",
        "preview_delete", "confirm_delete", "restore_memory",
        "list_proposals", "preview_proposal", "confirm_proposal", "reject_proposal",
        "list_requests", "preview_request", "confirm_request", "reject_request",
        "recall_log", "list_backups", "backup_now", "server_log",
        "librarian_chat", "librarian_clear", "librarian_import",
    )

    def __init__(self, paths: MemoryPaths):
        self._paths = paths
        self._previews = PreviewBook()
        self._librarian_obj = None

    def work_projects(self, offset=0):
        return Work(self._paths).run("list", "owner", offset=offset)

    def work_detail(self, name, offset=0):
        work = Work(self._paths)
        data = work.run("view", "owner", name)
        data["history"] = work.run("history", "owner", name, offset=offset)
        return data

    def work_outline(self, name, offset=0):
        return Work(self._paths).run("outline", "owner", name, offset=offset)

    def work_read(self, name, section, version=0):
        return Work(self._paths).run("owner_read", "owner", name, section=section, version=version, limit=12000)

    def work_chapter(self, name, section, version, title, body):
        return Work(self._paths).run("owner_chapter", "owner", name, section=section,
                                    version=version, title=title, body=body)

    def work_archive(self, name, archived):
        return Work(self._paths).run("archive" if archived else "restore", "owner", name)

    def work_correct(self, name, rev, fields):
        allowed = {"goal", "requirements", "progress", "next_step", "decisions",
                   "blockers", "verified", "refs"}
        if not isinstance(fields, dict) or not fields.keys() <= allowed:
            raise OwnerActionError("Invalid work fields.")
        return Work(self._paths).run("owner", "owner", name, rev=rev,
                                    done="Owner correction", **fields)

    def _healthy(self) -> bool:
        return inspect_launch(self._paths.database).is_healthy

    def _require_healthy(self) -> None:
        state = inspect_launch(self._paths.database)
        if not state.is_healthy:
            raise OwnerActionError(f"The memory database is not ready ({state.state}). "
                                   "Run `python -m amber_memory status` for details.")
