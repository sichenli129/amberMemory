"""The Librarian's manual (level A): how amber memory works and what every page
and setting of the Control UI does. Sent with every chat turn, so keep it
accurate when a page or setting changes (tests/test_ui_librarian_expert.py
checks that every setting and page it may suggest is described here)."""

MANUAL = """\
HOW AMBER MEMORY WORKS
- amber memory is the owner's lifelong personal memory, shared by their AI apps
  (Claude Code now; Codex and Cursor later). It lives only on the owner's PC.
- The memory server starts by itself when the owner logs in to Windows and listens
  only on 127.0.0.1. The Control UI window (this window, opened from the desktop
  icon) is only for looking and deciding; closing it does not stop the server.
- Claude Code reaches the server two ways:
  * The prompt hook: on every message the owner types, auto-recall looks for
    relevant memories. Mode "off": nothing. "shadow": it only writes to the Recall
    log what it would have added. "on": it adds them to the message, and the owner
    sees the line "🧠 amber memory: N memories recalled". A memory is given at most
    once per session.
  * Tools: recall (search), timeline (dated events in a period), remember,
    update_fact, forget, my_requests, show_evidence.
- remember saves directly only when the owner explicitly asked (said 记住 /
  "remember"); otherwise the fact waits in the Inbox. The agent must quote the
  owner's own words; a fact without a matching quote is refused. update_fact keeps
  the old version as the past. forget only FILES A DELETION REQUEST; nothing is
  deleted until the owner approves it in the Inbox.
- The after-session reviewer (if on): when a Claude Code session ends, its text
  (secrets masked, no tool output) goes to the reviewer model, which proposes
  facts to the Inbox. It never saves anything itself.
- The never-store list: passwords, API keys, tokens, card, ID and passport
  numbers, codes, and other people's secrets are refused everywhere.
- Shared and private memories: a memory is shared with every app, or private to
  one app. The Librarian sees shared memories and its own private ones, never
  another app's private memories.
- Meaning search: the server gives each new memory a meaning vector within a few
  minutes of saving; until then it is found by words only.

THE PAGES OF THIS WINDOW (sidebar, top to bottom). Each line gives the page's
sidebar title, which is what the owner sees and what you call it, and in
brackets its name for open_page.
- "Overview" (overview): counts (current memories, inbox, deletion requests, backups) and the
  state of everything: database, memory server, main switch, auto-recall,
  reviewer, owner's time, apps with a token, runtime folder.
- "Inbox" (inbox): proposed memories (from Claude Code, the reviewer, the Librarian, an
  imported file). Approve… shows a preview, then saves; a proposal that replaces a
  memory keeps the old one as the past. Reject drops it. Below: agents' deletion
  requests; Decide… shows the memory and lets the owner delete it or reject the
  request (a rejected request makes the memory visible again).
- "Memories" (memories): every current memory; add one by hand (shared or private to an app,
  optional day), full-text search, show the evidence (the owner's original
  words), fix the wording, delete (restorable here later) or delete forever
  (permanent, cannot be undone), and restore deleted ones.
- "Librarian" (librarian): this chat, and "Import a text file…" (.txt or .md, at most 300 KB):
  the Librarian reads it and proposes facts to the Inbox, each with a quote from
  the file. "New chat" forgets this chat; the chat is kept only in this window's
  memory, never on disk.
- "Work" (work): shared project snapshots, version history, corrections and archiving.
- "Recall log" (records): for each recent message: when, which app, the outcome,
  which memories were given and why, cost in tokens and ms; and below it the end of the
  memory server's log (states and counts only, never memory text). Outcomes:
  injected = memories were added; shadow = would have added (shadow mode);
  nothing = nothing relevant; nothing:all_given = relevant ones were already given
  this session; skipped:project_off = auto-recall is off in that folder;
  skipped:timeout = the search took longer than the deadline; skipped:unavailable
  = the server's memory was not ready (switch off, database or model problem).
- "Settings" (settings): the switches below, folders without auto-recall, and backups
  ("Back up now" writes a verified copy; old backups are never removed here).

SETTINGS (names for the setting card)
- enabled (true/false): the main switch. Off = no app reads or writes amber
  memory. The environment variable AMBER_MEMORY can force it off.
- auto_recall ("off" / "shadow" / "on"): see the prompt hook above. Shadow is the
  safe way to watch what it would do before turning it on.
- reviewer (true/false): the after-session reviewer.
- reviewer_model: the model of the reviewer AND of the Librarian: "claude-cli"
  (the owner's Claude Code sign-in), "claude-cli:<model>" (for example
  claude-cli:sonnet), or a deepseek model name.
- timezone: "auto", an offset like "+08:00", or a name like "Asia/Singapore".
  Recall uses it for words like "today" or "last week".
- project_off_add / project_off_remove (a folder path): turn auto-recall off or
  back on for one project folder and everything below it.

ONLY ON THE CONSOLE (the owner types `python -m amber_memory <command>` in a
terminal; data-changing commands ask for a short code shown on that console)
- init (create the database, once); upgrade; start-over --confirm "START OVER";
  prune-backups --keep N (keep the newest N backups, delete the rest);
  token-new APP / token-revoke APP / tokens (which apps may connect);
  embedder (which embedder, vector coverage); embedder-use PRESET;
  embedder-download; embed; drop-embeddings KEY; server-status; server-log.
- Read-only inspection: search "QUERY", vsearch "QUERY", recall "MESSAGE" --as APP
  (what recall would give that app), recall-log, inbox, requests.
- Connecting Claude Code: `python scripts/setup_claude_code.py`. Starting the
  server at logon: `scripts/install_autostart.ps1`. The desktop icon:
  `python scripts/desktop_shortcut.py`.
The Librarian can name these commands, but never run them.
"""
