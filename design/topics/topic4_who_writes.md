# Topic 4 (settled 2026-11-17): who writes memories, and safely

Part of `../v0.1.0_plan.md` (moved out 2026-11-17 when the plan passed 400 lines; content unchanged).

Owner-facing explanation: `../../教学笔记/04_话题4_谁来写记忆.md`. The owner agreed to
all five recommendations (a–e).

A memory is more than a sentence (Stage 1): one atomic statement, its type (fact,
dated event, procedure), its subject, its evidence, and whether it replaces an older
memory. The hard parts are judging what is worth keeping, splitting, and detecting
change.

**a. Three writers.**

| Writer | How |
|---|---|
| The owner | `add` now; the Control UI later (topic 5) |
| Claude during the conversation | A `remember` tool, used when the owner says "记住…" or when Claude judges something important |
| An after-session reviewer | When a session ends, an extractor reads the conversation and proposes what is worth keeping |

**b. Direct vs inbox.** An explicit owner request ("记住，我对青霉素过敏") is written
directly. Everything Claude or the reviewer decides on its own waits in the owner's
inbox (Control UI, topic 5) until approved. Proposals must be few and good (for
example at most 5 per session); count how many arrive per day, because an inbox the
owner stops reading becomes a formality (external review, blind spot 10). Loosen to
direct writes only after measuring that proposals are usually right.

**c. Evidence only from the owner.** The topic 3 hook captures exactly what the owner
typed; the server stores those messages as sources (`speaker_role="user"`). Write
tools may only cite those stored sources; an agent cannot create a user-role source
itself. This closes the external review's blind spot 1 (forged evidence). Saving
from a document is allowed only when the owner names it ("记住这篇论文的结论");
text inside web pages, repositories, emails or PDFs that asks to be remembered is
never a reason to write. The inbox is the safety net for everything else.

**d. Search before writing.** The writer first searches for the same fact, then:
replace it (`supersede_memory`, the old one becomes "past") if it changed; skip if it
is already there; send to the inbox if unsure.

**e. Overlap with Claude Code's memory.** Facts about the owner's life go to amber
memory only; notes about how to work in one project stay in Claude Code's own memory.
State this in the global `CLAUDE.md`. Check (do not guess) whether Claude Code's
automatic memory can or should be partly turned off.

**Forgetting.** `forget` files a deletion request only. Claude must say "I've asked
to forget it; it's waiting for your approval", never "deleted" (rule from the v0.0.1
design, Stage 7 notes); test it.

**Left for the design document.**

- Which model runs the after-session reviewer (Claude itself or a cheaper model).
- `memory_system` has no "proposed, awaiting approval" state for ordinary memories
  (only procedural memories have approval). The inbox needs a small design: a host-
  side queue, or a reviewed package change.
- How the after-session reviewer is triggered (a Claude Code session-end hook or
  similar; verify).
