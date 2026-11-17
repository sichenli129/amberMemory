# Topic 3 (settled 2026-11-17): every message through the Router in Claude Code

Part of `../v0.1.0_plan.md` (moved out 2026-11-17 when the plan passed 400 lines; content unchanged).

Owner-facing explanation: `../../教学笔记/03_话题3_每句话都经过Router.md`.

"Recall" = the whole Stage 5 read path: message → Router (search or not, older
versions, time window) → merged search → budget → the few memories handed to the
agent. **The Router decides whether to search**, never the hook or the agent. Topic 3
is only about making sure every message reaches it.

**Two ways in, both built (owner-approved).**

- **A. Hook (automatic, every message).** A Claude Code hook on prompt submit sends
  the typed message to the server; the server runs `recall`; the hook returns the
  result as extra context attached to the message (guard note first, as in Stage 6).
  The hook decides nothing; it forwards. Small talk costs about 0.
- **B. Read tools (the agent chooses).** For needs that appear mid-task and that the
  owner never typed (example: planning a trip, the agent looks up passport expiry).
  Read tools go through the same server and agent view. The exact tool list (for
  example `recall`, `timeline`, `show_evidence`) is set in the design document.

**Before building, verify in Claude Code's documentation (do not guess):** the hook
event name and its input (the prompt, the transcript path), how a hook adds context,
whether it can show a short line to the user, its timeout, and that a failing hook
never blocks the prompt.

**Owner-approved details.**

1. **Follow-ups:** recall gets the owner's previous message together with the current
   one, so "那她呢？" carries its topic. Measure it before trusting it (the external
   review's "one message only" blind spot).
2. **No repeats:** the server remembers which memories it already gave in this
   session and does not send them again.
3. **Everywhere:** the hook is installed for every Claude Code project (user-level
   settings), with a per-project off switch.
4. **Visible:** when memories are added, the owner sees a short line such as
   "🧠 2 memories added", if Claude Code supports showing one (verify).

**Switches.** Stopping the server turns off ALL of memory (hook, tools, and writing).
To stop only the automatic hook and keep the tools, use a setting, carried over from
Stage 6's `chat-recall`: `auto-recall off | shadow | on` (shadow = recall runs and is
logged, nothing is added). Agent's recommendation, accepted in principle by the owner
when told; confirm the exact command names in the design document.

**Limits (accepted).**

- No memory in cloud sessions (claude.ai/code on a remote machine cannot reach the
  owner's PC). Memory works only where Claude Code runs on his own computer.
- The Router and the 0.46 gate were tuned on short chat messages; long coding messages
  with pasted code may route oddly. Measure on real use; truncating or cleaning the
  text sent to the embedder may be needed.
- Each searched message adds about 80–160 tokens of context; the no-repeat rule keeps
  it from piling up.
- The hook must never block or delay a prompt beyond the deadline: server down, slow,
  or broken → the message goes through untouched.
