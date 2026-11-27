"""The Librarian (design section 9): chat about the memory, import a file.

context.py   which memories the model may see, as short names m1, m2, ...
prompts.py   its instructions (data first, task last)
lenient_json.py reading JSON with stray quotes inside text
actions.py   checking its suggestions (only suggestions; the owner decides)
service.py   the chat and the import, proposals to the inbox
"""
