# design/ — map

Why things are the way they are. Code does not depend on these files; read one only
when your task needs the reason behind a decision.

| File | What |
|---|---|
| `v0.1.0_plan.md` | The plan: the idea, decision table, milestones (section 6), binding rules (section 7), open items |
| `v0.1.0_design.md` | The approved design (M0); section 13 = the owner's answers, section 14 = portability rules |
| `milestones/M2_as_built.md` | The memory server and hooks as built |
| `milestones/M3_as_built.md` | Writing memories (writer, reviewer, inbox) as built, with measurements |
| `milestones/M4_as_built.md` | The Control UI and the Librarian as built |
| `milestones/librarian_expert_as_built.md` | The expert Librarian (levels A + B): manual, window snapshot, window cards |
| `topics/topic1_why_amber_memory.md` | Why amber memory when Claude Code has its own memory |
| `topics/topic2_always_on_server.md` | The always-on local server |
| `topics/topic3_router_every_message.md` | Every message goes through the Router |
| `topics/topic4_who_writes.md` | Who writes memories, and safely |
| `topics/topic5_librarian_control_ui.md` | The Librarian and the Control UI |
| `topics/topic6_never_store.md` | The "never store" list |

A finished milestone adds `milestones/M<n>_as_built.md`; a settled discussion adds
`topics/topic<n>_<name>.md`. Each goes in this table in the same commit.
