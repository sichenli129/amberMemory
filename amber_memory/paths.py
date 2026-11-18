"""Where amber memory keeps its runtime files (the runtime folder).

The runtime folder holds the database, settings, secrets and logs. It lives
outside every repository and is never committed. Resolution order:

1. an explicit ``home`` argument (tests always pass a temporary folder);
2. the environment variable ``AMBER_MEMORY_HOME``;
3. a generic default: ``C:\amberData`` on Windows (a plain ASCII folder at the
   drive root, outside synced folders), ``~/.amber_memory`` elsewhere.

No owner-specific value belongs here (portability rule 1, design section 14).
"""

import os
from dataclasses import dataclass
from typing import Optional

from memory_system.lifecycle.launch import certificate_path_for

HOME_ENV = "AMBER_MEMORY_HOME"

DATABASE_FILE = "memory.sqlite3"
SETTINGS_FILE = "settings.json"
SECRETS_FILE = "secrets.json"
BACKUP_DIR = "backups"
LOG_DIR = "logs"
TOKENS_FILE = "tokens.json"
CLIENT_TOKEN_DIR = "client_tokens"


def default_home() -> str:
    if os.name == "nt":
        return "C:\\amberData"
    return os.path.join(os.path.expanduser("~"), ".amber_memory")


@dataclass(frozen=True)
class MemoryPaths:
    home: str
    database: str
    certificate: str   # birth certificate: memory.launch.json
    settings: str      # switches: settings.json
    secrets: str       # API keys: secrets.json (never printed)
    backups: str       # backups/
    logs: str          # logs/
    tokens: str        # tokens.json: hashes of the apps' tokens -> agent ids
    client_tokens: str  # client_tokens/<agent>.token: the plain token an app sends


def resolve_paths(home: Optional[str] = None) -> MemoryPaths:
    """Explicit ``home`` wins, then AMBER_MEMORY_HOME, then the default."""
    home = os.path.abspath(home or os.environ.get(HOME_ENV) or default_home())
    database = os.path.join(home, DATABASE_FILE)
    return MemoryPaths(
        home=home,
        database=database,
        certificate=certificate_path_for(database),
        settings=os.path.join(home, SETTINGS_FILE),
        secrets=os.path.join(home, SECRETS_FILE),
        backups=os.path.join(home, BACKUP_DIR),
        logs=os.path.join(home, LOG_DIR),
        tokens=os.path.join(home, TOKENS_FILE),
        client_tokens=os.path.join(home, CLIENT_TOKEN_DIR),
    )
