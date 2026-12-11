"""Remote access for cloud connectors: the remote_access settings, the narrower
remote app (server/remote.py) over real HTTP as a tunnel would forward it, and
the entry point's rule that the remote listener never takes the local one down.
Synthetic data, fake embedder, temporary runtime folder."""

import asyncio
import json
import os
import socket
import threading
import time
import unittest
import urllib.error
import urllib.request

import uvicorn

from amber_memory import settings, tokens, usage_log
from amber_memory.server.__main__ import _config, _extra_server, _serve
from amber_memory.server.remote import build_remote_app
from amber_memory.tokens import TokenBook
from tests.clikit import CliTestBase
from tests.serverkit import ServerTestBase

PUBLIC = "amber.example.com"


def free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def start(app, port):
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port,
                                          log_level="error", access_log=False))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    for _ in range(200):
        if server.started:
            break
        time.sleep(0.02)
    return server, thread


class RemoteSettingsTests(CliTestBase):
    def test_off_by_default_and_when_garbled(self):
        self.assertIsNone(settings.remote_access(self.paths))
        os.makedirs(self.home)
        for raw in ('{"remote_access": true}',
                    '{"remote_access": {"enabled": true}}',
                    '{"remote_access": {"enabled": "yes", "public_host": "a.example.com",'
                    ' "agents": ["claude-duet"]}}',
                    '{"remote_access": {"enabled": true, "public_host": "a.example.com",'
                    ' "agents": []}}'):
            with open(self.paths.settings, "w", encoding="utf-8") as fh:
                fh.write(raw)
            self.assertIsNone(settings.remote_access(self.paths), raw)

    def test_set_validates_and_disable_turns_it_off(self):
        settings.set_remote_access(self.paths, PUBLIC, ["claude-duet", "claude-duet"])
        self.assertEqual(settings.remote_access(self.paths),
                         {"host": PUBLIC, "port": settings.DEFAULT_REMOTE_PORT,
                          "agents": ["claude-duet"]})
        bad = [("localhost", ["a"], 47331), ("127.0.0.1", ["a"], 47331),
               ("Amber.Example.com", ["a"], 47331), ("x.localhost", ["a"], 47331),
               ("amber.example.com/mcp", ["a"], 47331), (PUBLIC, [], 47331),
               (PUBLIC, ["not an id!"], 47331), (PUBLIC, ["a"], 80),
               (PUBLIC, ["a"], settings.server_port(self.paths))]
        for host, agents, port in bad:
            with self.assertRaises(ValueError, msg=(host, agents, port)):
                settings.set_remote_access(self.paths, host, agents, port)
        settings.disable_remote_access(self.paths)
        self.assertIsNone(settings.remote_access(self.paths))


class RemoteAppTests(ServerTestBase):
    def setUp(self):
        super().setUp()
        self.port = free_port()
        settings.set_remote_access(self.paths, PUBLIC, ["claude-duet"], self.port)
        self.tok = {}
        for agent in ("claude-duet", "claude-code"):
            tokens.new_token(self.paths, agent)
            with open(tokens.client_token_path(self.paths, agent), encoding="utf-8") as fh:
                self.tok[agent] = fh.read().strip()
        app = build_remote_app(self.service(), TokenBook(self.paths),
                               settings.remote_access(self.paths))
        self.server, thread = start(app, self.port)
        self.addCleanup(lambda: (setattr(self.server, "should_exit", True), thread.join(5)))

    def http(self, path, token="claude-duet", host=PUBLIC, body=None):
        headers = {"Content-Type": "application/json", "Accept": "application/json, text/event-stream"}
        if token:
            headers["Authorization"] = f"Bearer {self.tok.get(token, token)}"
        if host:
            headers["Host"] = host
        request = urllib.request.Request(
            f"http://127.0.0.1:{self.port}{path}", headers=headers,
            method="POST" if body is not None else "GET",
            data=None if body is None else json.dumps(body).encode("utf-8"))
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        try:
            with opener.open(request, timeout=10) as response:
                return response.status
        except urllib.error.HTTPError as exc:
            return exc.code

    def mcp(self, calls, token="claude-duet"):
        from mcp import ClientSession
        from mcp.client.streamable_http import streamablehttp_client

        async def run():
            async with streamablehttp_client(
                    f"http://127.0.0.1:{self.port}/mcp",
                    headers={"Authorization": f"Bearer {self.tok[token]}",
                             "Host": PUBLIC}) as (read, write, _):
                async with ClientSession(read, write) as session:
                    await session.initialize()
                    names = sorted(t.name for t in (await session.list_tools()).tools)
                    answers = [(await session.call_tool(n, a)).content[0].text for n, a in calls]
                    return names, answers
        return asyncio.run(run())

    def test_tools_work_through_the_public_name(self):
        names, (found, private, saved) = self.mcp([
            ("recall", {"query": "morning coffee"}),
            ("recall", {"query": "Penang trip plan"}),
            ("remember", {"text": "我对花生过敏", "quote": "记住：我对花生过敏"})])
        self.assertEqual(names, ["forget", "my_requests", "recall", "remember",
                                 "show_evidence", "timeline", "update_fact"])
        self.assertIn("latte", found)
        self.assertNotIn("Penang", private)          # another agent's private memory
        self.assertIn("NOT saved yet", saved)       # no prompt hook: inbox only
        month = os.listdir(usage_log.usage_dir(self.paths))[0][6:13]
        agents = {e["agent"] for e in usage_log.read_month(self.paths, month)}
        self.assertEqual(agents, {"claude-duet"})

    def test_only_the_listed_agents_tokens(self):
        initialize = {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {
            "protocolVersion": "2025-06-18", "capabilities": {},
            "clientInfo": {"name": "t", "version": "1"}}}
        self.assertEqual(self.http("/mcp", body=initialize), 200)
        self.assertEqual(self.http("/mcp", token="claude-code", body=initialize), 401)
        self.assertEqual(self.http("/mcp", token=None, body=initialize), 401)
        self.assertEqual(self.http("/mcp", token="wrong", body=initialize), 401)

    def test_only_the_public_host(self):
        body = {"jsonrpc": "2.0", "id": 1, "method": "ping"}
        self.assertEqual(self.http("/mcp", host=f"127.0.0.1:{self.port}", body=body), 403)
        self.assertEqual(self.http("/mcp", host="evil.example", body=body), 403)
        self.assertNotEqual(self.http("/mcp", host=f"{PUBLIC}:443", body=body), 403)

    def test_no_hooks_and_no_health(self):
        for path in ("/health", "/hook/prompt", "/hook/session-end", "/mcp/", "/"):
            body = None if path == "/health" else {}
            self.assertEqual(self.http(path, body=body), 404, path)


class EntryPointTests(unittest.TestCase):
    def test_a_taken_remote_port_does_not_stop_the_local_server(self):
        async def hello(scope, receive, send):
            await send({"type": "http.response.start", "status": 200, "headers": []})
            await send({"type": "http.response.body", "body": b"ok"})

        local_port = free_port()
        blocker = socket.socket()
        blocker.bind(("127.0.0.1", 0))
        blocker.listen()
        self.addCleanup(blocker.close)
        local = uvicorn.Server(_config(hello, local_port))
        extra = _extra_server(_config(hello, blocker.getsockname()[1]))
        warnings = []
        log = type("Log", (), {"warning": lambda self, *a: warnings.append(a)})()
        thread = threading.Thread(target=lambda: asyncio.run(_serve(local, [extra], log)))
        thread.start()
        for _ in range(250):
            if local.started and warnings:
                break
            time.sleep(0.02)
        try:
            with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(
                    f"http://127.0.0.1:{local_port}/", timeout=5) as response:
                self.assertEqual(response.read(), b"ok")
            self.assertEqual(len(warnings), 1)
        finally:
            local.should_exit = True
            thread.join(10)
        self.assertFalse(thread.is_alive())


if __name__ == "__main__":
    unittest.main()
