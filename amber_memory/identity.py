"""How amber memory constructs actors.

The store trusts the ActorContext it is handed, so the real security rule is
who may construct the owner actor:

- the owner actor comes ONLY from human-authenticated paths: commands typed at
  this PC's console (cli/) and clicks in the desktop Control UI (ui/);
- every agent path (the memory server's tools and hooks) uses the agent actor
  of the calling app, named by the server from its token (for example
  "claude-code"), never chosen by an LLM. Being the source of information
  (speaker_role="user") is not owner authority.

The owner's actor_id is the plain string "owner"; no real name enters the
database.
"""

from memory_system import ActorContext, schema

OWNER_ACTOR_ID = "owner"


def cli_owner_actor() -> ActorContext:
    """Owner authority for a command the owner typed at this PC's console.

    Never call this from the memory server, a tool, or any path an LLM drives.
    """
    return ActorContext(actor_type="owner", actor_id=OWNER_ACTOR_ID)


def ui_owner_actor() -> ActorContext:
    """Owner authority for a click the owner made in the desktop Control UI
    (amber_memory/ui). The same owner; a separate name so every caller says
    which human path it is. Never call it from the Librarian's model output.
    """
    return ActorContext(actor_type="owner", actor_id=OWNER_ACTOR_ID)


def agent_actor(agent_id: str) -> ActorContext:
    """The agent actor for an app or agent id such as "claude-code".

    Agent ids are short slugs ([A-Za-z0-9_.-], at most 64 characters), never
    sentences: ValidationError otherwise.
    """
    schema.validate_slug_identifier(agent_id, "agent_id")
    return ActorContext(actor_type="agent", actor_id=agent_id)
