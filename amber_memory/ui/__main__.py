"""Open the Control UI: `python -m amber_memory.ui` (or `pythonw` for no console).

The page is loaded by a file:// address with http_server=False. pywebview
starts its own local web server whenever a window's address is a plain path
(webview.util.is_local_url), even with http_server=False, so the address
here is always a file:// URI; tests/test_ui_window.py checks no port opens.
"""

import logging
import os
import pathlib
import sys

from ..paths import resolve_paths
from .backend import Backend
from .bridge import make_bridge

STATIC = pathlib.Path(__file__).resolve().parent / "static"
ICON = pathlib.Path(__file__).resolve().parent / "amber.ico"     # scripts/draw_icon.py
APP_ID = "amber.memory.control-ui"      # so the taskbar shows amber's icon, not Python's


def page_url() -> str:
    url = (STATIC / "index.html").as_uri()
    assert url.startswith("file://")            # never a plain path (see above)
    return url


def main(argv=None) -> int:
    try:
        import webview
    except ImportError:
        print("The Control UI needs pywebview: pip install \"pywebview>=5,<7\"", file=sys.stderr)
        return 1
    paths = resolve_paths()
    os.makedirs(paths.logs, exist_ok=True)
    logging.basicConfig(filename=os.path.join(paths.logs, "ui.log"), level=logging.WARNING,
                        format="%(asctime)s %(levelname)s %(name)s %(message)s")
    backend = Backend(paths)
    if sys.platform == "win32":
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_ID)
    webview.create_window("amber memory", url=page_url(), js_api=make_bridge(backend),
                          width=1280, height=840, min_size=(1000, 640))
    # private_mode: WebView2 keeps no cookies or cache on disk for this window.
    webview.start(http_server=False, private_mode=True, icon=str(ICON))
    return 0


if __name__ == "__main__":
    sys.exit(main())
