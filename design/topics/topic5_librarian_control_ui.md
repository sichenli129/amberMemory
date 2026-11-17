# Topic 5 (settled 2026-11-17): the Librarian and the Control UI

Part of `../v0.1.0_plan.md` (moved out 2026-11-17 when the plan passed 400 lines; content unchanged).

Owner-facing explanation: `../../教学笔记/05_话题5_Librarian与控制界面.md`. The owner
agreed to a, b, c; he changed d and e (import) as below.

**a. The Librarian proposes only.** An owner-facing assistant with no persona inside
the Control UI, for managing memory (not for daily conversation, which happens in
Claude Code). Jobs: search and explain (with evidence), clean-up suggestions
(duplicates, outdated items), help with the inbox, explaining the recall log, and
later imports. It proposes; the owner clicks; MemoryStore executes. It never writes or
deletes by itself (already the v0.0.1 design, "Librarian assistant").

**b. One "extraction model" setting** powers the Librarian and the topic 4
after-session reviewer. Start with DeepSeek v4-pro (key already exists, cheap, works
in China); switch to Claude through Anthropic's API (separate key, pay-per-use) if
the proposals are not good enough. Decide by measurement.

**c. The Control UI.**

- One owner-only program holding: server status and start/stop, the `auto-recall`
  switch and other settings (timezone, per-project off list), the inbox (deletion
  requests, proposed memories, agent supersessions), browse / search / add / correct /
  delete memories, the recall log, backups, and the Librarian.
- A **desktop window, not a localhost web page**: Claude Code can `curl` any local
  web address, so a web page would expose owner powers to the agent.
- A **separate program from the memory server**: the server has no owner powers to
  misuse.
- Turning memory off may be easy; turning it on only through owner paths. No AI tool
  flips any switch. The settings file lives in the protected memory folder (topic 2),
  because an agent that can edit it could flip a switch without the UI.
- Console commands stay as the backup.

**d/e. Import (owner's decision, overriding the agent's proposal).** Importing
Ivy-era memories is **not part of v0.1.0**. After the Control UI is done, the owner
will give the Librarian past memories as .txt files and review its proposals; the
details are decided then. This matches the v0.0.1 design's Librarian flow ("十分
pastes or uploads historical material → Librarian extracts candidates → owner
approves"). Keep `C:\amber3000_v0.0.1\shards\Ivy\memories\` untouched as the
archive (113-line `amber.txt`, 335-line `amber_memory.txt`, 215-turn
`memory_logs.json`, 1.5 MB `memory_stories/`; sizes only, contents not read).
Ideas recorded for later, not decided: condensed files first; only facts about the
owner; Ivy role-play skipped or marked with `content_mode` "playful"/"roleplay".

**Build order (agent's proposal, to fix in the design document):**

1. Server + hook + read tools, tested with memories the owner adds by hand.
2. Writers + inbox.
3. Control UI + Librarian.
4. (Later, outside v0.1.0) imports through the Librarian.
