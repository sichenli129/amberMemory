---
name: handoff
description: End-of-session handoff for a vibe-foundation project. Updates CURRENT_WORKING_STATUS.md, applies the documentation triggers from AGENTS.md, and runs the doc checker. Use when the user says /handoff, "wrap up", "hand off", or asks to finish a session of meaningful work.
---

# Handoff

Leave the project so a fresh agent with no memory of this session can continue.

1. **List what changed this session.** Use `git status` and `git diff --stat`
   (or your own record of edits). Separate code, tests, and docs.

2. **Apply the documentation triggers** in `AGENTS.md` to each change. For
   every row that matches, update exactly that file. If nothing documented
   changed, update nothing and say so. Do not write implementation status
   anywhere except `CURRENT_VERSION.md`.

3. **Update `CURRENT_VERSION.md`** only if what the program can do, or how it
   was verified, changed. Use the honest level: implemented and tested,
   implemented but not field-tested, designed or stubbed. A mock is not a
   field test.

4. **Rewrite `CURRENT_WORKING_STATUS.md` in place:**
   - `Last updated:` today's date.
   - Current goal: one sentence.
   - Work in progress: anything half-done, with the exact file and what remains.
   - Latest verification: replace the old entry. Exact command, result, what
     was not tested, whether real services were used.
   - Blockers: decisions only the user can make.
   - Next actions: numbered, concrete, first one immediately doable.
   Do not append history; git has it. Stay under 60 lines.

5. **Run `python tools/check_docs.py`** and fix every problem it reports.

6. **Report to the user** in a few lines: what changed, which docs you updated
   and why, verification status, and the next action. Suggest a commit message
   if there are uncommitted changes; do not commit unless asked.
