"""Overview and settings for the Control UI (mixed into backend.Backend).

Each setting the window can change is one the console can change too, with
the same rule; the window's click stands in for the console's typed code.
"""

from memory_system import MemoryStore, inspect_launch, list_backups

from .. import server_probe, settings, tokens
from ..owner_time import normalize_timezone, owner_now
from ..writer.inbox import Inbox


class StatusApi:
    def status(self) -> dict:
        paths = self._paths
        state = inspect_launch(paths.database)
        running, memory_state = server_probe.probe(paths)
        info = {
            "database_state": state.state, "database_detail": state.detail,
            "database_path": paths.database, "home": paths.home,
            "server_running": running, "server_memory": memory_state,
            "server_port": settings.server_port(paths),
            "inbox": Inbox(paths).count(),
            "backups": len(list_backups(paths.backups, paths.database)),
            "apps": tokens.agents(paths),
            "memories_stored": None, "memories_current": None, "pending_requests": None,
        }
        if state.is_healthy:
            with MemoryStore(paths.database) as store:
                info["memories_stored"], info["memories_current"] = store.count_memories()
                info["pending_requests"] = len(store.list_deletion_requests(status="pending"))
        info.update(self.get_settings())
        return info

    def get_settings(self) -> dict:
        paths = self._paths
        return {
            "enabled": settings.stored_enabled(paths),
            "kill_switch": settings.kill_switch_active(),
            "agents_may_use": settings.integration_allowed(paths),
            "auto_recall": settings.stored_auto_recall(paths),
            "auto_recall_effective": settings.auto_recall_mode(paths),
            "reviewer": settings.stored_reviewer(paths),
            "reviewer_effective": settings.reviewer_enabled(paths),
            "reviewer_model": settings.extraction_model(paths),
            "timezone": settings.stored_timezone(paths),
            "owner_time": owner_now(paths).strftime("%Y-%m-%d %H:%M %z"),
            "project_off": settings.stored_project_off(paths),
        }

    def set_setting(self, name, value) -> dict:
        paths = self._paths
        if name == "enabled":
            settings.set_enabled(paths, _bool(value))
        elif name == "auto_recall":
            if value not in settings.RECALL_MODES:
                raise ValueError("auto-recall is off, shadow or on")
            settings.set_auto_recall(paths, value)
        elif name == "reviewer":
            settings.set_reviewer(paths, _bool(value))
        elif name == "reviewer_model":
            if not settings.valid_extraction_model(value):
                raise ValueError("use claude-cli, claude-cli:<model> (for example "
                                 "claude-cli:sonnet), or a deepseek model name")
            settings.set_extraction_model(paths, value.strip())
        elif name == "timezone":
            settings.set_timezone(paths, normalize_timezone(str(value)))
        elif name == "project_off_add":
            settings.set_project_off(paths, _folder(value), True)
        elif name == "project_off_remove":
            settings.set_project_off(paths, _folder(value), False)
        else:
            raise ValueError("Unknown setting.")
        return self.get_settings()


def _bool(value) -> bool:
    if not isinstance(value, bool):
        raise ValueError("expected on or off")
    return value


def _folder(value) -> str:
    if not isinstance(value, str) or not value.strip() or len(value) > 1000:
        raise ValueError("give a folder path")
    return value.strip()
