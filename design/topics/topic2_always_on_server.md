# Topic 2 (settled 2026-11-17): the always-on local server

Part of `../v0.1.0_plan.md` (moved out 2026-11-17 when the plan passed 400 lines; content unchanged).

Owner-facing explanation: `../../教学笔记/02_话题2_常驻服务器.md`.

**What it is.** One background program on the owner's PC that holds the database
file, the embedding model, and every MemoryStore rule. Claude Code talks to it over
MCP; it never opens the database file itself.

**Transport.** MCP over HTTP on `127.0.0.1` (Claude Code connects to a local URL),
not a stdio server that Claude Code launches per session. Verify Claude Code's exact
HTTP MCP configuration and transport before building; do not guess.

**Why (the reasons the owner accepted).**

1. The embedding model loads once: 30–40 s cold start and about 1–2.5 GB of RAM. Per
   session, every Claude Code window would pay both, and memory would be dead during
   each load.
2. Automatic recall on every message (topic 3) needs a warm model answering fast.
3. One process writes, so there is no race between writers.
4. New memories can be embedded right after they are written (a memory without a
   vector is invisible to meaning search, Stage 4).

**Speed (measured in v0.0.1 Stage 6, CPU).** Local MCP overhead: a few milliseconds.
A searched message: about 0.3 s, dominated by embedding the query. Small talk the
Router skips: about 0. The model's own reply takes seconds, so memory is a small part
of the wait. Keep a hard deadline (Stage 6 used 2 s): past it, the turn proceeds
without memories. The GPU (RTX 5070 Ti, sm_120) was unusable with the installed
PyTorch in Stage 6 runs; a CUDA 12.8+ build is an optional speed-up, not required.

**When the server is down.** Claude Code works normally without memory. Fail fast
(connection refused, no waiting) and tell the owner memory is offline. Nothing can be
written while it is down; the agent must say a "remember this" was not saved, never
pretend.

**Decided details (owner, 2026-11-17).** Start automatically with Windows. Keep the
model loaded all the time; measure real RAM use on the owner's laptop and revisit
(fallback option: unload after a few idle hours, reload on the next message at a
30–40 s cost).

**Safety requirements.**

- Listen on `127.0.0.1` only; never reachable from the network, never through the
  Cloudflare tunnel.
- A secret token per app, kept out of every repository; the server maps each token to
  an `agent_id` (for example `claude-code`). The LLM never chooses its identity.
- Auto-restart after a crash. Writes are atomic (Stage 1), so a crash cannot leave a
  half-written memory.
- Owner commands (approve, hard delete, backups, upgrade, start-over) stay console
  commands in a separate process with the typed console code; they are never reachable
  through the server. SQLite WAL lets both processes share the file. Stop the server
  before `upgrade` or `start-over`.

**Left for the design document.** Autostart mechanism (Task Scheduler or the Startup
folder), port, where tokens are stored, restart procedure, an idle-unload policy if
RAM turns out to be a problem.
