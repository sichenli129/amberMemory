"""Previews waiting for the owner's click.

A data-changing action happens in two calls: ``preview_*`` computes what will
happen and returns a one-use token; ``confirm_*`` runs exactly that preview.
So what the owner clicks on is what they saw, and a preview that went stale
(another change in between) fails in the store instead of acting on new data.
"""

import secrets
import threading
import time

from ..owner import OwnerActionError

TTL_SEC = 600


class PreviewBook:
    def __init__(self, clock=time.monotonic):
        self._clock = clock
        self._items = {}
        self._lock = threading.Lock()

    def put(self, kind: str, payload) -> str:
        token = secrets.token_urlsafe(16)
        with self._lock:
            self._drop_old()
            self._items[token] = (kind, payload, self._clock())
        return token

    def take(self, token, kind: str):
        with self._lock:
            self._drop_old()
            item = self._items.get(token) if isinstance(token, str) else None
            if item is None or item[0] != kind:
                raise OwnerActionError("This preview expired or was already used; "
                                       "open it again.")
            del self._items[token]
            return item[1]

    def _drop_old(self):
        now = self._clock()
        for token in [t for t, item in self._items.items() if now - item[2] > TTL_SEC]:
            del self._items[token]
