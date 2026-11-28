"""Owner actions shared by the console commands (cli/) and the Control UI (ui/).

Each action is split into a read-only preview and the change itself, so both
front ends show exactly the same preview before the owner confirms (the
console with a typed code, the window with a click). These functions act with
owner authority: call them only from those two human-driven paths, never from
the memory server, a tool, or anything an LLM drives (identity.py).

proposals.py  approve an inbox proposal (create, or supersede the memory it names)
notes.py      add memories the owner typed (console `add`, the window's Add form)
deletions.py  agents' deletion requests; the owner's soft / hard delete, restore,
              wording fix
"""


class OwnerActionError(Exception):
    """The action cannot run; the message is safe to show the owner."""
