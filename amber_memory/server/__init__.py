"""The always-on memory server (design section 4, milestone M2).

worker.py          the one thread that owns the store and the embedding model
sessions.py        per-session memory in RAM: previous message, memories given
recall_service.py  what happens to a message (the hook) and in the read tools
write_service.py   the write tools: remember, update_fact, forget, my_requests,
                   show_evidence (rules from writer/)
app.py             the HTTP surface: MCP tools, /hook/prompt, /health, token check
__main__.py        `python -m amber_memory.server`

The server holds no owner powers and never imports the Control UI.
"""
