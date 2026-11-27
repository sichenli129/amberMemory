"""The one object the window's page can reach (pywebview's js_api).

pywebview exposes every public method of the js_api object, walks into its
attributes, and dispatches a call by attribute path, even to names that start
with an underscore. So the bridge has exactly one public method, ``call``,
holds nothing reachable by attribute, and dispatches only to the names in
``Backend.ACTIONS``. Each answer is ``{"ok": true, "data": ...}`` or
``{"ok": false, "error": "..."}``; unexpected errors are logged by type only
and shown as a plain sentence, never with stored text or a traceback.
"""

import logging

from memory_system import (ConflictError, DependencyError, NotFoundError, StaleWriteError,
                           ValidationError)

from ..owner import OwnerActionError

log = logging.getLogger("amber_memory.ui")

_PLAIN = (OwnerActionError, ValueError, ConflictError, NotFoundError, ValidationError,
          DependencyError)
_STALE = "This memory changed since the page showed it; it was reloaded. Try again."


def make_bridge(backend):
    actions = frozenset(backend.ACTIONS)

    def call(self, name, args=None):
        if not isinstance(name, str) or name not in actions:
            return {"ok": False, "error": "Unknown action."}
        if args is None:
            args = []
        if not isinstance(args, list):
            return {"ok": False, "error": "Bad arguments."}
        try:
            return {"ok": True, "data": getattr(backend, name)(*args)}
        except StaleWriteError:
            return {"ok": False, "error": _STALE, "stale": True}
        except _PLAIN as exc:
            return {"ok": False, "error": str(exc) or type(exc).__name__}
        except TypeError:
            return {"ok": False, "error": "Bad arguments."}
        except Exception as exc:                       # never crash the window
            log.error("action %s failed: %s", name, type(exc).__name__)
            return {"ok": False, "error": f"Something went wrong ({type(exc).__name__}); "
                                          "nothing more is known. The console commands "
                                          "still work."}

    def __getattribute__(self, attr):
        if attr != "call":
            raise AttributeError(attr)
        return object.__getattribute__(self, attr)

    def __dir__(self):                                 # what pywebview lists
        return ["call"]

    bridge_type = type("AmberOwnerBridge", (), {"call": call, "__dir__": __dir__,
                                                "__getattribute__": __getattribute__})
    return bridge_type()
