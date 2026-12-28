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

    def chapter(self, key="01-model", version=0, body="细节", **kw):
        return self.w.run("chapter", "claude", "Demo", self.a, section=key, title="模型",
                          body=body, version=version, **kw)

    def test_chapter_scope_and_versions(self):
        self.chapter(body="甲" * 5000)
        self.chapter("02-api", body="private detail")
        self.chapter(version=1, body="新版")
        self.assertEqual(self.chapter(version=2, body="新版"), {"unchanged": 2})
        state = self.w.run("resume", "codex", "Demo")
        self.assertEqual(state["rev"], 1)
        self.assertEqual(state["document"]["sections"], 2)
        self.assertNotIn("新版", str(state))
        self.assertNotIn("private detail", str(self.w.run("outline", "codex", "Demo")))
        self.assertNotIn("新版", str(self.w.run("history", "codex", "Demo")))
        with self.assertRaisesRegex(ValueError, "Conflict"):
            self.chapter(version=1)
        old = self.w.run("read", "codex", "Demo", section="01-model", version=1)
        self.assertEqual(old["next"], 1200)
        self.assertEqual(old["body"], "甲" * 1200)
        ui = Backend(self.paths)
        self.assertEqual(len(ui.work_read("Demo", "01-model", 1)["body"]), 5000)
        self.assertEqual(ui.work_read("Demo", "01-model")["body"], "新版")
        self.assertEqual(ui.work_read("Demo", "02-api")["body"], "private detail")
        ui.work_chapter("Demo", "01-model", 2, "模型", "新内容")
        self.assertEqual(ui.work_outline("Demo")["sections"][0]["version"], 3)

    def test_upgrade_and_bounded_context(self):
        import sqlite3
        from contextlib import closing
        with closing(sqlite3.connect(self.w.path)) as db:
            db.execute("DROP TABLE chapters")  # simulate the V1 schema in this temporary home
        before = self.w.run("resume", "claude", "Demo", self.a)
        for n in range(21):
            self.chapter(f"topic-{n:02}", body="章" * 12000)
        after = self.w.run("resume", "claude", "Demo", self.a)
        self.assertEqual(before["state"], after["state"])
        self.assertLess(len(json.dumps(after)) - len(json.dumps(before)), 5)
        outline = self.w.run("outline", "codex", "Demo")
        self.assertEqual(outline["next"], 20)
        tail = self.w.run("outline", "codex", "Demo", offset=outline["next"])
        self.assertEqual(len(tail["sections"]), 1)
        with self.assertRaises(ValueError):
            self.w.run("read", "codex", "Demo", section="topic-00", limit=4001)

    def test_chapter_guards(self):
        for body in (" ", "a" * 12001, "sk-" + "AbC123xyz" * 7):
            with self.assertRaises(ValueError):
                self.chapter(body=body)
        with self.assertRaises(ValueError):
            self.chapter("../test")
        with self.assertRaises(ValueError):
            self.w.run("chapter", "other", "Demo", self.a, section="a", title="a", body="a")
        self.w.run("create", "other", "Other", goal="goal", done="created")
        self.chapter()
        self.assertFalse(self.w.run("outline", "other", "Other")["sections"])
        self.w.run("archive", "owner", "Demo")
        with self.assertRaises(ValueError):
            self.chapter(version=1, body="changed")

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
        doc = dict(name="Demo", section="setup")
        result = asyncio.run(tool("doc_update", **doc, session=sid, version=0, title="准备", body="detail-x"))
        self.assertEqual(json.loads(result)["version"], 1)
        brief = asyncio.run(tool("resume", name="Demo"))
        self.assertIn("Handoff.md", brief)
        self.assertNotIn("detail-x", brief)
        self.assertIn("setup", asyncio.run(tool("doc_outline", name="Demo")))
        self.assertIn("detail-x", asyncio.run(tool("doc_read", **doc)))
