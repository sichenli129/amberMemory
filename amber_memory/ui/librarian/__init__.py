"""The Librarian (design section 9): chat about the memory and this window,
import a file. It only suggests; every change is the owner's click.

service.py        the chat and the import, proposals to the inbox
context.py        which memories the model may see, as short names m1, m2, ...
manual.py         level A: how amber works, every page and setting (sent each turn)
snapshot.py       level A: the window right now (settings, counts, inbox p1.., deletion
                  requests r1.., recent recall log), read-only
prompts.py        its instructions (data first, task last)
lenient_json.py   reading JSON with stray quotes inside text
actions.py        checking its suggestions: memory cards (add, replace, delete)
window_actions.py level B: window cards (setting, approve/reject proposal, decide
                  request, backup, open page), checked against the snapshot
"""
