# Topic 1 (settled 2026-11-16): why amber memory when Claude Code has memory

Part of `../v0.1.0_plan.md` (moved out 2026-11-17 when the plan passed 400 lines; content unchanged).

Claude Code's own memory = `CLAUDE.md` files (loaded whole every session; one global,
one per project) + auto memory (a per-project folder of small notes with an index
loaded at session start). Good for "how to work with the owner in this project";
simple, readable, no server or model.

What it cannot do, and amber memory can (this is what v0.1.0 must deliver):

1. **Cross-project and cross-app**: auto memory belongs to one project folder; Codex
   and Cursor never see it. Amber: one database everywhere.
2. **Scale**: it works by loading text into the prompt (fine at ~50 notes, impossible
   at thousands), with no meaning search. Amber: searches each message, loads a few.
3. **Time**: no "last week", no "true in September". Amber: dated events, windows,
   valid-at.
4. **History**: overwriting loses the old version. Amber: new versions, old ones kept
   as "past".
5. **Evidence**: no link to the source. Amber: every memory cites a source.
6. **Governance**: any agent can silently rewrite or delete a note. Amber: agents add
   only, deletion is owner-approved, everything audited.
7. **Bilingual meaning search**: none. Amber: built and measured.

Where amber is weaker today (say so, do not hide it): unproven on real data (~100
synthetic memories); weak on list questions ("which friends in Singapore", recall
0.65); sees one message only (follow-ups like "那她呢？" fail); more moving parts;
quality depends entirely on what gets written (topic 4).

Agreed layering:

| Layer | Holds | Loaded |
|---|---|---|
| Core profile (a few dozen lines, global `CLAUDE.md`) | Who the owner is, how he likes to be helped | Always |
| Amber memory | Everything else about his life | Searched on every message |
| Project `CLAUDE.md` | How to work in one codebase | In that project |

Whether Claude Code's auto memory stays on or is turned off to avoid duplicates is
decided in topic 4.
