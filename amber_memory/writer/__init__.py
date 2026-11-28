"""Writing memories (M3): what may be stored, and how proposals wait for the owner.

never_store.py  spot secret-shaped text (keys, passwords, card / ID numbers)
rules.py        the fixed write rules: clean text, quotes, "remember" cues,
                duplicate / similar thresholds, memory fields
inbox.py        the inbox file (inbox.sqlite3): proposals waiting for approval
transcript.py   reading a Claude Code session transcript, secrets masked
reviewer.py     the after-session reviewer: transcript -> model -> inbox
extractors.py   the model behind the reviewer and the Librarian (isolated
                `claude -p`, or DeepSeek)

The memory server runs this code; it holds no owner powers (it never imports
owner/ or ui/, tests/test_boundaries.py).
"""
