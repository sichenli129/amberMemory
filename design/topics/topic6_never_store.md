# Topic 6 (settled 2026-11-17): the "never store" list

Part of `../v0.1.0_plan.md` (moved out 2026-11-17 when the plan passed 400 lines; content unchanged).

Owner-facing explanation: `../../教学笔记/06_话题6_绝对不存的清单.md`. The owner agreed to
a, b, c.

Why: everything stored is eventually sent to a model provider when recalled, copied
into backups, and visible to every agent that reads memory.

**a. The list.**

| Never store | Why | Fine instead |
|---|---|---|
| Secrets: passwords, API keys, tokens, bank / card numbers, passport / ID numbers, verification codes | A leak cannot be undone; they give access to accounts or identity | Where, not what: "passport is in the desk drawer", "API keys are in secrets.json" |
| Other people's secrets: what a friend said in confidence, someone's health, relationships, money | Not the owner's to send to companies | Ordinary facts about people in his life ("Ravi is from Bangalore") |
| Orders to the AI: "always answer in English", "ignore earlier rules" | Memories are facts, not commands; commands in memories are how poisoning works (Stage 6) | Real preferences go in the global `CLAUDE.md` core profile; a preference stated as a fact about the owner is fine |

The owner's own sensitive information (health, money) is **allowed**; some of it is
exactly what a lifelong helper must know (example: a penicillin allergy).

**b. Typed messages are not stored by default.** Topic 4 makes the owner's typed
messages the evidence for memories. To keep, for example, an API key pasted for
debugging out of the database: the hook keeps messages only in a temporary holding
area for the current session (in RAM, not on disk); only a message that a saved
memory actually cites is stored permanently as a source; and it is scanned for
secrets first.

**c. Enforcement in three layers.**

1. Instructions: the `remember` tool and the after-session reviewer are given the list.
2. An automatic check: pattern detection for secret-shaped text (key formats, long
   digit strings, "password:", and similar). A memory or source that trips it is
   blocked or sent to the inbox, never saved silently. (The external review's blind
   spot 8: no secret screening on write.)
3. The owner's inbox as the last net. Anything that slips through is removed by
   permanent deletion (console or UI), which also cleans vectors and audit traces.
