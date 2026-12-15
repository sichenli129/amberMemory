"""The desktop Control UI (milestone M4): `python -m amber_memory.ui`.

A pywebview window (Microsoft Edge WebView2 on Windows) showing local files
from static/ by a file:// address, so no web server and no network port is
opened (tests/test_ui_window.py checks it). Built on Tabler (MIT, vendored in
static/vendor/, see its LICENSE files).

bridge.py        the one object the page can reach; dispatches to ACTIONS only
backend.py       ACTIONS, health checks; mixes in the parts below
status_api.py    overview and settings
memories_api.py  browse, search, evidence, add, correct, delete, restore
inbox_api.py     proposals and agents' deletion requests
records_api.py   recall log, backups, server log
previews.py      one-use preview tokens: the click runs what the owner saw
librarian_api.py the Librarian's three actions, and the window snapshot it reads
librarian/       the Librarian (chat about the memory, import; it only proposes)
__main__.py      opens the window (amber.ico: its icon, scripts/draw_icon.py)

page_work.js       project handoffs and owner corrections
static/ (the page; every file builds text nodes, never HTML from strings):
  index.html, app.css     shell with the strict policy; amber's few style additions
  js/dom.js               h() element builder, icons, date formats
  js/api.js               Amber.api(name, ...args) -> the bridge
  js/widgets.js           modal, toast, card, badge, quote, empty state
  js/main.js              sidebar, page switching by #hash, light / dark
  js/page_<name>.js       one page each: overview, inbox, memories, librarian,
                          records (recall log), settings
  js/librarian_cards.js   the Librarian's suggestion cards (each opens a normal preview)
  js/icons.js             icon shapes from Tabler Icons
  vendor/                 Tabler CSS and licenses (see vendor/README.md)

The memory server never imports this package (tests/test_boundaries.py).
"""
