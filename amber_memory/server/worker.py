"""The one thread that owns the memory store and the embedding model.

An SQLite connection belongs to the thread that opened it, and the model is
large (about 1–2.5 GB, 30–40 s to load), so the server has exactly one worker:

- at start it loads the chosen embedder once and keeps it (design topic 2);
- every request is a job: a function ``fn(store, ready)`` run on this thread,
  returned through a ``concurrent.futures.Future``;
- a caller that stops waiting cancels its job if it has not started yet, so a
  slow moment never piles up stale work;
- the always-on server keeps the store open (``idle_close=None``) and, when
  idle, sends the model a tiny query every KEEP_WARM_SEC: measured on the
  owner's PC (2026-11-23), the first message after several idle minutes took
  over 2 s (past the hook's deadline) while a warm one took about 30 ms, because
  Windows lets an idle model's memory go cold. Stop the server before the
  owner's `upgrade` or `start-over` (they need the file free). With a number,
  ``idle_close`` closes the store after that many idle seconds instead.

The worker never decides what is allowed; it re-checks ``integration_allowed``
(switch ON and database healthy) before every job and refuses otherwise.
"""

import queue
import threading
import time
from concurrent.futures import Future
from dataclasses import dataclass
from typing import Callable, Optional

from memory_system import ActorContext, MemoryStore, inspect_launch

from .. import settings
from ..embedders import build_embedder, read_choice
from ..paths import MemoryPaths

IDLE_CLOSE_SEC = 60.0
KEEP_WARM_SEC = 120.0
# Reads nothing private: an agent id no app uses, so it sees shared memories only.
_KEEP_WARM_READER = ActorContext("agent", "amber-keep-warm")
RETRY_SEC = 60.0


class Unavailable(Exception):
    """Memory cannot be used right now (switch off, not healthy, no model)."""


@dataclass(frozen=True)
class Ready:
    """What a job gets besides the store: the embedder's calibrated gate, and
    the embedder itself (the write rules compare document vectors)."""
    preset: str
    min_score: float
    embedder: object = None


class MemoryWorker:
    def __init__(self, paths: MemoryPaths, *, build=None,
                 idle_close: Optional[float] = IDLE_CLOSE_SEC,
                 keep_warm: Optional[float] = None,
                 retry: float = RETRY_SEC, say: Callable[[str], None] = print):
        self.paths = paths
        self._build = build or (lambda choice: build_embedder(
            choice, secrets_path=paths.secrets))
        self._idle_close, self._retry, self._say = idle_close, retry, say
        self._keep_warm = keep_warm
        self.warm_ups = 0                      # keep-warm queries sent (for tests)
        self._lock = threading.Lock()
        self._jobs: "queue.Queue[Optional[tuple]]" = queue.Queue()
        self._thread: Optional[threading.Thread] = None
        self._state, self._detail = "idle", ""
        self._failed_at = 0.0

    # -- public ----------------------------------------------------------------

    def start(self) -> None:
        """Start loading the model in the background (returns at once)."""
        with self._lock:
            if self._thread is not None and self._thread.is_alive():
                return
            if self._state == "unavailable" and \
                    time.monotonic() - self._failed_at < self._retry:
                return
            self._state, self._detail = "loading", ""
            self._thread = threading.Thread(target=self._work, daemon=True,
                                            name="amber-memory-worker")
            self._thread.start()

    def status(self) -> tuple:
        """(state, detail): idle, loading, ready, or unavailable."""
        with self._lock:
            return self._state, self._detail

    def submit(self, fn: Callable) -> Future:
        """Run ``fn(store, ready)`` on the worker. The Future fails with
        Unavailable when memory cannot be used now."""
        future: Future = Future()
        self.start()
        state, detail = self.status()
        if state != "ready":
            future.set_exception(Unavailable(f"{state}: {detail}" if detail else state))
            return future
        self._jobs.put((fn, future))
        return future

    def stop(self, timeout: float = 10.0) -> None:
        thread = self._thread
        if thread is not None and thread.is_alive():
            self._jobs.put(None)
            thread.join(timeout)

    # -- the thread ---------------------------------------------------------------

    def _unavailable(self, detail: str) -> None:
        with self._lock:
            self._state, self._detail = "unavailable", detail
            self._failed_at = time.monotonic()
        self._say(f"[amber memory] unavailable: {detail}")

    def _work(self) -> None:
        ready = self._load()
        if ready is None:
            return
        store = None
        wait = min(t for t in (self._idle_close, self._keep_warm, 3600.0) if t is not None)
        try:
            while True:
                try:
                    item = self._jobs.get(timeout=wait)
                except queue.Empty:
                    store = self._quiet_tick(store, ready.embedder)
                    continue
                if item is None:
                    return
                store = self._run_job(item, store, ready)
        finally:
            _close(store)
            with self._lock:
                if self._state == "ready":
                    self._state, self._detail = "idle", ""

    def _load(self):
        """Load the chosen embedder; Ready, or None after marking unavailable."""
        try:
            if not settings.integration_allowed(self.paths):
                return self._unavailable("switch off or database not healthy")
            choice = read_choice(self.paths)
            if choice is None:
                return self._unavailable("no embedder chosen (run `embedder-use`)")
            if choice.preset.min_score is None:
                return self._unavailable(
                    f"embedder {choice.preset.name} has no calibrated min_score")
            started = time.perf_counter()
            embedder = self._build(choice)
            embedder.embed_query("warm up")          # loads the model now
        except Exception as exc:
            return self._unavailable(f"embedder not usable ({type(exc).__name__})")
        ready = Ready(choice.preset.name, choice.preset.min_score, embedder)
        with self._lock:
            self._state, self._detail = "ready", ready.preset
        self._say(f"[amber memory] ready ({ready.preset}, "
                  f"{time.perf_counter() - started:.0f} s to load)")
        return ready

    def _quiet_tick(self, store, embedder):
        """No job for a while: close the idle store, or keep the search warm."""
        if self._idle_close is not None:
            store = _close(store)
        if self._keep_warm is None:
            return store
        try:
            if settings.integration_allowed(self.paths):
                if store is None:
                    store = self._open(embedder)
                # A real (tiny) search, not just the model: measured
                # 2026-11-23, warming only the model still left the
                # first search after a quiet spell at 1.4 s (38 ms warm).
                # As every app that has a token: each reader keeps its
                # own search index (memory_system), so warming one
                # reader does not warm the others.
                for reader in self._warm_readers():
                    store.agent_view(reader).hybrid_search("keep warm", limit=1)
                # Trusted host code: vectors for memories the owner
                # approved at the console (the CLI loads no model).
                store.sync_embeddings(limit=50)
            else:
                embedder.embed_query("keep warm")
            self.warm_ups += 1
        except Exception:
            pass                                     # the next real job will report it
        return store

    def _run_job(self, item, store, ready):
        """Run one queued job on the store; returns the store (closed after errors)."""
        fn, future = item
        if not future.set_running_or_notify_cancel():
            return store                             # the caller stopped waiting
        try:
            if not settings.integration_allowed(self.paths):
                store = _close(store)
                raise Unavailable("switch off or database not healthy")
            if store is None:
                store = self._open(ready.embedder)
            future.set_result(fn(store, ready))
        except Exception as exc:
            if not isinstance(exc, Unavailable):
                store = _close(store)
            future.set_exception(exc)
        return store

    def _warm_readers(self) -> list:
        """The readers keep-warm searches as: each app with a token (read-only)."""
        from ..tokens import agents                      # host module, no cycle at import
        readers = []
        for agent_id in agents(self.paths)[:10]:
            try:
                readers.append(ActorContext("agent", agent_id))
            except Exception:
                continue
        return readers or [_KEEP_WARM_READER]

    def _open(self, embedder) -> MemoryStore:
        state = inspect_launch(self.paths.database)
        if not state.is_healthy:
            raise Unavailable(f"database {state.state}")
        return MemoryStore(self.paths.database, embedder=embedder).open()


def _close(store):
    if store is not None:
        try:
            store.close()
        except Exception:
            pass
    return None
