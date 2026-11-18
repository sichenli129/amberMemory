"""Shared fixtures for the memory server tests: a temporary runtime folder with
an initialised database, two synthetic memories, a fake embedder, and the
switches on. Never the real runtime folder.

Not collected by unittest discovery (file name does not start with `test`).
"""

import threading
import time
import uuid

from amber_memory import settings
from amber_memory.embedders import write_choice
from amber_memory.identity import agent_actor, cli_owner_actor
from amber_memory.server.recall_service import RecallService
from amber_memory.server.worker import MemoryWorker
from memory_system import MemoryStore
from memory_system.tests.fake_embedder import HashingEmbedder
from tests.clikit import CliTestBase

PRESET = "local-qwen3-0.6b"       # only its name and min_score (0.46) are used


class GateEmbedder(HashingEmbedder):
    """A fake embedder whose queries wait until the test opens the gate."""

    def __init__(self):
        super().__init__(synonyms={"latte": "coffee", "咖啡": "coffee"})
        self.open = threading.Event()
        self.open.set()
        self.fail = False

    def embed_query(self, text):
        self.open.wait(20)
        if self.fail:
            raise RuntimeError("model crashed")
        return super().embed_query(text)


class ServerTestBase(CliTestBase):
    def setUp(self):
        super().setUp()
        self.run_cli("init")
        self.embedder = GateEmbedder()
        with MemoryStore(self.paths.database, embedder=self.embedder) as store:
            self.shared = self._memory(store, cli_owner_actor(),
                                       "The owner drinks a latte coffee every morning.")
            self.private = self._memory(store, agent_actor("other-app"),
                                        "The Penang trip plan is kept by other-app.",
                                        private_to="other-app")
            store.sync_embeddings()
        write_choice(self.paths, PRESET)
        settings.set_enabled(self.paths, True)
        settings.set_auto_recall(self.paths, "on")
        self.said = []

    @staticmethod
    def _memory(store, actor, text, private_to=None):
        source = store.create_source(actor, str(uuid.uuid4()), source_type="manual_import",
                                     speaker_role="user", content=text, channel="cli",
                                     agent_id=private_to).outcome_ids("source")[0]
        fields = dict(text=text, memory_type="semantic", subject_type="user",
                      subject_id="owner", attributed_to="user", scope_type="shared",
                      content_mode="factual", epistemic_status="asserted",
                      event_status="not_applicable", evidence=[(source, "primary")])
        if private_to:
            fields.update(scope_type="agent_private", agent_id=private_to)
        return store.create_memory(actor, str(uuid.uuid4()), **fields).outcome_ids("memory")[0]

    def worker(self, **options):
        worker = MemoryWorker(self.paths, build=lambda choice: self.embedder,
                              say=self.said.append, **options)
        self.addCleanup(worker.stop)
        return worker

    def ready(self, worker):
        worker.start()
        for _ in range(500):
            if worker.status()[0] in ("ready", "unavailable"):
                break
            time.sleep(0.01)
        return worker

    def service(self, deadline=5.0, **options):
        return RecallService(self.ready(self.worker(**options)), deadline=deadline,
                             say=self.said.append)

    @staticmethod
    def payload(prompt, session="s1", cwd="C:\\work\\demo"):
        return {"prompt": prompt, "session_id": session, "cwd": cwd,
                "hook_event_name": "UserPromptSubmit"}
