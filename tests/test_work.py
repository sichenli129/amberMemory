import asyncio
import json
import unittest
from tempfile import TemporaryDirectory

from amber_memory.paths import resolve_paths
from amber_memory.work import Work, session_key
from amber_memory.ui.backend import Backend
from tests.test_server_app import LiveServerBase


class WorkTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.paths = resolve_paths(tmp.name)
        self.w = Work(self.paths)
        self.a = self.w.run("create", "claude", "Demo", goal="目标", done="created")["session"]

    def test_overlap_and_history(self):
        b = self.w.run("resume", "codex", "demo")["session"]
        self.w.run("update", "claude", "Demo", self.a, 1, done="edit", verified="passed")
        with self.assertRaisesRegex(ValueError, "Conflict"):
            self.w.run("update", "codex", "Demo", b, 1, done="stale")
        with self.assertRaisesRegex(ValueError, "Resume"):
            self.w.run("update", "codex", "Demo", b, 2, done="guess")
        fresh = Work(self.paths).run("resume", "codex", "Demo", b)
        self.assertEqual(fresh["state"]["verified"], "passed")
        self.w.run("update", "codex", "Demo", b, 2, done="new")
        history = self.w.run("history", "claude", "Demo")
        self.assertEqual([r["rev"] for r in history], [3, 2, 1])
        self.assertEqual(self.w.run("view", "owner", "Demo")["state"]["verified"], "")

    def test_owner_controls(self):
        ui = Backend(self.paths)
        ui.work_correct("Demo", 1, {"goal": "new"})
        self.assertEqual(ui.work_detail("Demo")["state"]["goal"], "new")
        ui.work_archive("Demo", True)
        self.assertTrue(ui.work_projects()[0]["archived"])
        with self.assertRaises(ValueError):
            self.w.run("resume", "claude", "Demo")
        ui.work_archive("Demo", False)
        self.assertFalse(ui.work_detail("Demo")["archived"])

    def test_validation(self):
        for value in ("x" * 400, "sk-" + "AbC123xyz" * 7):
            with self.assertRaises(ValueError):
                self.w.run("update", "claude", "Demo", self.a, 1, done=value)
        self.assertEqual(self.w.run("list", "claude")[0]["rev"], 1)


class WorkHttpTests(LiveServerBase):
    def test_edit_filter(self):
        import os
        import sys
        import subprocess
        from tests.test_server_app import HOOK

        w = Work(self.paths)
        key = session_key("claude-code", "demo")
        w.run("create", "claude-code", "Demo", key, goal="Ship", done="created")

        def send(event, **params):
            data = dict(session_id="demo", hook_event_name=event, tool_input=params)
            return subprocess.check_output(
                [sys.executable, "-I", "-S", HOOK, "claude-code", "work"],
                input=json.dumps(data).encode(),
                env=dict(os.environ, AMBER_MEMORY_HOME=self.paths.home, AMBER_MEMORY_HOOK_OFF=""))

        send("PostToolUse", file_path="notes.md")
        self.assertEqual(send("Stop"), b"")
        send("PostToolUse", command="*** Begin Patch\n*** Update File: code.py\n*** End Patch")
        self.assertEqual(json.loads(send("Stop"))["decision"], "block")
        w.run("update", "claude-code", "Demo", key, 1, done="saved")
        self.assertEqual(send("Stop"), b"")
        send("PostToolUse", file_path="demo.ts")
        self.assertEqual(json.loads(send("Stop"))["decision"], "block")

    def test_two_conversations(self):
        from mcp import ClientSession
        from mcp.client.streamable_http import streamablehttp_client

        async def tool(op, **args):
            async with streamablehttp_client(
                    f"http://127.0.0.1:{self.port}/mcp",
                    headers={"Authorization": f"Bearer {self.token}"}) as (read, write, _):
                async with ClientSession(read, write) as client:
                    await client.initialize()
                    reply = await client.call_tool("project_" + op, args)
                    return reply.content[0].text

        def stop(**kw):
            return self.http("/hook/work", dict(session_id="first", hook_event_name="Stop", **kw))[1]

        sid = session_key("claude-code", "first")
        prompt = self.http("/hook/prompt", self.payload("create project", "first"))[1]
        self.assertIn(sid, str(prompt))
        start = asyncio.run(tool("create", name="Demo", goal="Ship", session=sid))
        self.assertIn("Project created", start)
        self.assertEqual(stop(), {})
        self.http("/hook/work", dict(session_id="first", hook_event_name="PostToolUse"))
        self.assertEqual(stop()["decision"], "block")
        self.assertEqual(stop(stop_hook_active=True), {})
        self.assertEqual(stop(), {})
        self.assertEqual(self.http("/hook/work", dict(session_id="other", hook_event_name="Stop"))[1], {})
        saved = asyncio.run(tool("update", name="Demo", session=sid, rev=1,
                                 done="fixed", next_step="verify"))
        self.assertEqual(json.loads(saved), {"saved": 2})
        self.assertEqual(stop(), {})
        second = asyncio.run(tool("resume", name="Demo", session=session_key("claude-code", "second")))
        self.assertIn("fixed", second)
        self.assertIn("verify", second)
        self.assertNotIn(sid, second)
