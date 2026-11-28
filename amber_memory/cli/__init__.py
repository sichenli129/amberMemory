"""The owner's command line: python -m amber_memory <command>.

run.py              which commands need the console code, main()
parser.py           the argument parser (one function per group of commands)
commands.py         class _Cli: status, init, health, backups, switch, browse,
                    deletion requests; mixes in the files below
add_commands.py     add (memories typed by the owner)
inbox_commands.py   inbox, approve-proposal, reject-proposal, reviewer, reviewer-model
recall_commands.py  recall (what an agent would be given)
server_commands.py  tokens, project-off/on, server-status, server-log
setting_commands.py auto-recall, timezone, recall-log
vector_commands.py  embedder, embed, vsearch, drop-embeddings
console.py          the console window: the confirmation code, safe printing

Data-changing commands call owner/ for their preview and change. Never expose
any of this to an LLM.
"""

from .run import main

__all__ = ["main"]
