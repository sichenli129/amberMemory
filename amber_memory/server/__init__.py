"""The always-on memory server (design section 4, milestone M2).

worker.py          the one thread that owns the store and the embedding model
sessions.py        per-session memory in RAM: previous message, memories given
prompt_router.py   clean Codex screenshot prompts and route recall follow-ups
recall_service.py  what happens to a message (the hook) and in the read tools
write_service.py   the write tools: remember, update_fact, forget, my_requests,
                   show_evidence (rules from writer/)
app.py             builds the HTTP app; the host and token check (_Guard)
work_tools.py      Work MCP tools backed by amber_memory/work.py
tools.py           the MCP tools agents see (their docstrings are the descriptions)
hooks.py           /hook/prompt, /hook/session-end, /health
__main__.py        `python -m amber_memory.server`

The server holds no owner powers and never imports the Control UI.
"""
