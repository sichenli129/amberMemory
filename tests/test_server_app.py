"""The memory server over real HTTP: a uvicorn server on a free local port in a
thread, the MCP client library, and scripts/hook_client.py as Claude Code
would run it. Synthetic data, fake embedder, temporary runtime folder."""

import asyncio
import json
import os
import socket
import subprocess
import sys
import threading
import time
import unittest
import urllib.error
import urllib.request

import uvicorn

from amber_memory import settings, tokens, usage_log
from amber_memory.server.app import build_app
from amber_memory.tokens import TokenBook
from tests.serverkit import ServerTestBase

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HOOK = os.path.join(REPO, "scripts", "hook_client.py")


def free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


class LiveServerBase(ServerTestBase):
    def setUp(self):
        super().setUp()
        self.port = free_port()
        settings.set_server_port(self.paths, self.port)
        tokens.new_token(self.paths, "claude-code")
        with open(tokens.client_token_path(self.paths, "claude-code"), encoding="utf-8") as fh:
            self.token = fh.read().strip()
        self.svc = self.service()
        app = build_app(self.svc, TokenBook(self.paths), self.port)
        self.server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=self.port,
                                                    log_level="error", access_log=False))
        thread = threading.Thread(target=self.server.run, daemon=True)
        thread.start()
        for _ in range(200):
            if self.server.started:
                break
            time.sleep(0.02)
        self.addCleanup(lambda: (setattr(self.server, "should_exit", True), thread.join(5)))

    def http(self, path, body=None, token=True, host=None):
        headers = {"Content-Type": "application/json"}
        if token:
            headers["Authorization"] = f"Bearer {self.token if token is True else token}"
        if host:
            headers["Host"] = host
        request = urllib.request.Request(
            f"http://127.0.0.1:{self.port}{path}", headers=headers, method="POST" if body is not None else "GET",
            data=None if body is None else json.dumps(body).encode("utf-8"))
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        try:
            with opener.open(request, timeout=10) as response:
                return response.status, json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            return exc.code, None


class HttpTests(LiveServerBase):
    def test_health_needs_a_token_and_the_right_host(self):
        self.assertEqual(self.http("/health"), (200, {"ok": True, "memory": "ready"}))
        self.assertEqual(self.http("/health", token=False)[0], 401)
        self.assertEqual(self.http("/health", token="wrong")[0], 401)
        self.assertEqual(self.http("/health", host="evil.example:80")[0], 403)

    def test_the_prompt_hook_endpoint(self):
        status, answer = self.http("/hook/prompt", self.payload(
            "does the owner drink coffee in the morning"))
        self.assertEqual(status, 200)
        self.assertIn("latte", answer["hookSpecificOutput"]["additionalContext"])
        status, answer = self.http("/hook/prompt", {"nonsense": True})
        self.assertEqual((status, answer), (200, {}))

    def test_mcp_tools_over_streamable_http(self):
        from mcp import ClientSession
        from mcp.client.streamable_http import streamablehttp_client

        async def run():
            async with streamablehttp_client(
                    f"http://127.0.0.1:{self.port}/mcp",
                    headers={"Authorization": f"Bearer {self.token}"}) as (read, write, _):
                async with ClientSession(read, write) as session:
                    await session.initialize()
                    names = sorted(t.name for t in (await session.list_tools()).tools)
                    found = await session.call_tool("recall", {"query": "morning coffee"})
                    private = await session.call_tool("recall", {"query": "Penang trip plan"})
                    return names, found.content[0].text, private.content[0].text

        names, found, private = asyncio.run(run())
        self.assertEqual(names, ["forget", "my_requests", "project_create", "project_doc_outline",
                                 "project_doc_read", "project_doc_update", "project_history",
                                 "project_list", "project_resume", "project_update", "recall", "remember",
                                 "show_evidence", "timeline", "update_fact"])
        self.assertIn("latte", found)
        self.assertIn("[id ", found)                # tools show ids for update/forget
        self.assertNotIn("Penang", private)        # another agent's private memory
        month = os.listdir(usage_log.usage_dir(self.paths))[0][6:13]
        logged = [(e["tool"], e["outcome"]) for e in usage_log.read_month(self.paths, month)]
        self.assertEqual(logged[0], ("recall", "hit"))     # every tool call is logged
        self.assertEqual(len(logged), 2)

    def test_remember_over_mcp_needs_a_message_the_hook_saw(self):
        from mcp import ClientSession
        from mcp.client.streamable_http import streamablehttp_client

        async def call(text, quote):
            async with streamablehttp_client(
                    f"http://127.0.0.1:{self.port}/mcp",
                    headers={"Authorization": f"Bearer {self.token}"}) as (read, write, _):
                async with ClientSession(read, write) as session:
                    await session.initialize()
                    result = await session.call_tool("remember", {"text": text, "quote": quote})
                    return result.content[0].text

        # Before its hook sent anything, the app counts as hook-less: inbox only.
        self.assertIn("NOT saved yet", asyncio.run(call("我对花生过敏", "我对花生过敏")))
        self.http("/hook/prompt", self.payload("记住：我对花生过敏，吃了会起疹子"))
        self.assertIn("must be the user's own words",
                      asyncio.run(call("我对猫过敏", "我对猫毛过敏")))
        self.assertTrue(asyncio.run(call("我对花生过敏", "我对花生过敏")).startswith("Saved"))

    def test_the_session_end_endpoint_answers_at_once(self):
        status, answer = self.http("/hook/session-end",
                                   {"session_id": "s1", "transcript_path": "C:/nowhere.jsonl"})
        self.assertEqual((status, answer), (200, {}))


class HookClientTests(LiveServerBase):
    def run_hook(self, payload, agent="claude-code", env=None):
        environment = dict(os.environ, AMBER_MEMORY_HOME=self.home, **(env or {}))
        started = time.perf_counter()
        done = subprocess.run([sys.executable, HOOK, agent], input=json.dumps(payload).encode(),
                              capture_output=True, env=environment, timeout=30)
        return done.returncode, done.stdout.decode("utf-8"), time.perf_counter() - started

    def test_codex_and_claude_hooks_can_recall_independently(self):
        tokens.new_token(self.paths, "codex")
        for agent in ("codex", "claude-code"):
            with self.subTest(agent=agent):
                payload = self.payload("does the owner drink coffee in the morning")
                payload.update(session_id=agent + "-test", hook_event_name="UserPromptSubmit")
                code, out, _ = self.run_hook(payload, agent=agent)
                self.assertEqual(code, 0)
                hook = json.loads(out)["hookSpecificOutput"]
                self.assertEqual(hook["hookEventName"], "UserPromptSubmit")
                self.assertIn("latte", hook["additionalContext"])

    def test_it_prints_the_servers_answer(self):
        code, out, seconds = self.run_hook(self.payload("does the owner drink coffee in the morning"))
        self.assertEqual(code, 0)
        answer = json.loads(out)
        self.assertIn("latte", answer["hookSpecificOutput"]["additionalContext"])
        self.assertIn("1 memory recalled", answer["systemMessage"])

    def test_the_session_end_call_prints_nothing(self):
        environment = dict(os.environ, AMBER_MEMORY_HOME=self.home)
        done = subprocess.run([sys.executable, HOOK, "claude-code", "session-end"],
                              input=json.dumps({"session_id": "s1"}).encode(),
                              capture_output=True, env=environment, timeout=30)
        self.assertEqual((done.returncode, done.stdout), (0, b""))
        done = subprocess.run([sys.executable, HOOK, "claude-code", "no-such-endpoint"],
                              input=b"{}", capture_output=True, env=environment, timeout=30)
        self.assertEqual((done.returncode, done.stdout), (0, b""))

    def test_nothing_to_add_prints_nothing(self):
        code, out, _ = self.run_hook(self.payload("哈哈哈"))
        self.assertEqual((code, out), (0, ""))

    def test_every_failure_is_silent_exit_0_and_quick(self):
        code, out, _ = self.run_hook(self.payload("coffee"), agent="no-such-app")
        self.assertEqual((code, out), (0, ""))                    # no token file
        with open(tokens.client_token_path(self.paths, "claude-code"), "w") as fh:
            fh.write("wrong-token\n")
        code, out, _ = self.run_hook(self.payload("coffee"))
        self.assertEqual((code, out), (0, ""))                    # refused by the server
        self.server.should_exit = True
        time.sleep(0.5)
        code, out, seconds = self.run_hook(self.payload("coffee"))
        self.assertEqual((code, out), (0, ""))                    # server down
        self.assertLess(seconds, 10)


if __name__ == "__main__":
    unittest.main()
