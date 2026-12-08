"""MemoryWorker: one thread owns the store and the model; it refuses when
memory may not be used, and frees the database file when idle."""

import os
import time
import unittest

from amber_memory import settings
from amber_memory.embedders.config import config_path
from amber_memory.embedders import write_choice
from amber_memory.identity import cli_owner_actor
from amber_memory.server.worker import Unavailable
from memory_system import MemoryStore
from tests.serverkit import ServerTestBase


def count(store, ready):
    return store.count_memories(), ready.min_score


class WorkerTests(ServerTestBase):
    def test_jobs_run_on_the_worker_with_the_calibrated_gate(self):
        worker = self.ready(self.worker())
        self.assertEqual(worker.status(), ("ready", "local-qwen3-0.6b"))
        (stored, current), min_score = worker.submit(count).result(5)
        self.assertEqual((stored, current, min_score), (2, 2, 0.46))

    def test_while_loading_jobs_are_refused_at_once(self):
        self.embedder.open.clear()
        worker = self.worker()
        started = time.perf_counter()
        future = worker.submit(count)
        with self.assertRaises(Unavailable):
            future.result(1)
        self.assertLess(time.perf_counter() - started, 0.5)
        self.embedder.open.set()

    def test_no_embedder_or_no_calibrated_gate_means_unavailable(self):
        os.remove(config_path(self.paths))
        worker = self.ready(self.worker())
        self.assertEqual(worker.status()[0], "unavailable")
        write_choice(self.paths, "dashscope-v4")               # min_score not measured
        worker = self.ready(self.worker(retry=0.0))
        self.assertIn("min_score", worker.status()[1])

    def test_switching_off_refuses_the_next_job(self):
        worker = self.ready(self.worker())
        settings.set_enabled(self.paths, False)
        with self.assertRaises(Unavailable):
            worker.submit(count).result(5)

    def test_a_model_that_cannot_load_is_retried_later(self):
        self.embedder.fail = True
        worker = self.ready(self.worker(retry=0.0))
        self.assertEqual(worker.status()[0], "unavailable")
        self.embedder.fail = False
        self.ready(worker)
        self.assertEqual(worker.status()[0], "ready")

    def test_a_cancelled_job_never_runs(self):
        worker = self.ready(self.worker())
        ran = []
        self.embedder.open.clear()
        blocker = worker.submit(lambda store, ready: store.agent_view(
            __import__("amber_memory.identity", fromlist=["x"]).agent_actor("a")
        ).vector_search("latte"))
        late = worker.submit(lambda store, ready: ran.append(1))
        self.assertTrue(late.cancel())
        self.embedder.open.set()
        blocker.result(5)
        time.sleep(0.1)
        self.assertEqual(ran, [])

    def test_keep_warm_queries_the_model_when_idle_and_keeps_the_store_open(self):
        worker = self.ready(self.worker(idle_close=None, keep_warm=0.05))
        worker.submit(count).result(5)
        time.sleep(0.4)
        self.assertGreater(worker.warm_ups, 2)
        self.assertEqual(worker.submit(count).result(5)[0], (2, 2))   # still works

    def test_a_memory_approved_elsewhere_gets_its_vector_within_seconds(self):
        worker = self.ready(self.worker(idle_close=None, keep_warm=60, embed_check=0.05))
        worker.submit(count).result(5)
        with MemoryStore(self.paths.database) as store:     # like the window: no model
            self._memory(store, cli_owner_actor(), "The owner trains six days a week.")
        missing = lambda store, ready: store.embedding_status().missing
        time.sleep(0.4)
        self.assertEqual(worker.submit(missing).result(5), 0)
        self.assertEqual(worker.warm_ups, 0)                # warming keeps its own pace

    def test_vectors_catch_up_while_jobs_keep_arriving_and_only_when_always_on(self):
        busy = self.ready(self.worker(idle_close=None, keep_warm=60, embed_check=0.05))
        with MemoryStore(self.paths.database) as store:
            self._memory(store, cli_owner_actor(), "The owner trains six days a week.")
        missing = lambda store, ready: store.embedding_status().missing
        for _ in range(30):                                  # never 0.05 s without a job
            busy.submit(count).result(5)
            time.sleep(0.02)
        self.assertEqual(busy.submit(missing).result(5), 0)
        busy.stop()
        with MemoryStore(self.paths.database) as store:
            self._memory(store, cli_owner_actor(), "The owner likes oolong tea.")
        closing = self.ready(self.worker(idle_close=0.05))   # not the always-on server
        time.sleep(0.3)
        self.assertEqual(closing.submit(missing).result(5), 1)

    def test_the_database_file_is_released_when_idle(self):
        worker = self.ready(self.worker(idle_close=0.1))
        worker.submit(count).result(5)
        time.sleep(0.5)
        code, out = self.run_cli("start-over", "--confirm", "START OVER")
        self.assertEqual(code, 0, out)


if __name__ == "__main__":
    unittest.main()
