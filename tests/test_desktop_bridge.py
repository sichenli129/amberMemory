"""scripts/desktop_bridge.py as Claude Desktop runs it: a stdio MCP client (the
MCP library's own) starts the bridge, which talks to a real server on a free
local port. Plus the failures a chat must see plainly: server down, bad token.
Synthetic data, temporary runtime folder."""

import asyncio
import json
import os
import subprocess
import sys

from amber_memory import tokens
from tests.test_server_app import LiveServerBase, free_port

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BRIDGE = os.path.join(REPO, "scripts", "desktop_bridge.py")
AGENT = "claude-desktop"


class DesktopBridgeTests(LiveServerBase):
    def setUp(self):
        super().setUp()
        tokens.new_token(self.paths, AGENT)
        self.env = dict(os.environ, AMBER_MEMORY_HOME=self.home)

    def raw(self, *messages, env=None):
        """Send JSON-RPC lines to a bridge process; its answers, parsed."""
        lines = "".join(json.dumps(m) + "\n" for m in messages).encode("utf-8")
        done = subprocess.run([sys.executable, "-I", "-S", BRIDGE, AGENT], input=lines,
                              capture_output=True, env=env or self.env, timeout=30)
        return done.returncode, [json.loads(x) for x in done.stdout.decode().splitlines()]

    def test_the_mcp_library_uses_the_tools_through_the_bridge(self):
        from mcp import ClientSession, StdioServerParameters
        from mcp.client.stdio import stdio_client

        params = StdioServerParameters(command=sys.executable,
                                       args=["-I", "-S", BRIDGE, AGENT], env=self.env)

        async def run():
            async with stdio_client(params) as (read, write):
                async with ClientSession(read, write) as session:
                    await session.initialize()
                    names = sorted(t.name for t in (await session.list_tools()).tools)
                    found = await session.call_tool("recall", {"query": "morning coffee"})
                    saved = await session.call_tool("remember", {"text": "I like tea",
                                                                 "quote": "I like tea a lot"})
                    return names, found.content[0].text, saved.content[0].text

        names, found, saved = asyncio.run(run())
        self.assertIn("recall", names)
        self.assertIn("latte", found)
        self.assertNotIn("Penang", found)               # another app's private memory
        self.assertIn("NOT saved yet: proposed to the user's inbox", saved)  # no hook
        self.assertIn("cannot show the server", saved)

    def test_notifications_get_no_answer(self):
        code, answers = self.raw({"jsonrpc": "2.0", "method": "notifications/initialized"},
                                 {"jsonrpc": "2.0", "id": 7, "method": "ping"})
        self.assertEqual(code, 0)
        self.assertEqual([a.get("id") for a in answers], [7])

    def test_a_stopped_server_gives_a_plain_error(self):
        self.server.should_exit = True
        env = dict(self.env)
        from amber_memory import settings
        settings.set_server_port(self.paths, free_port())      # nothing listens there
        code, answers = self.raw({"jsonrpc": "2.0", "id": 1, "method": "ping"}, env=env)
        self.assertEqual(code, 0)
        self.assertIn("not reachable", answers[0]["error"]["message"])

    def test_a_wrong_token_is_reported_and_no_token_stops_at_once(self):
        with open(tokens.client_token_path(self.paths, AGENT), "w", encoding="utf-8") as fh:
            fh.write("wrong")
        code, answers = self.raw({"jsonrpc": "2.0", "id": 2, "method": "ping"})
        self.assertIn("refused this app's token", answers[0]["error"]["message"])
        os.remove(tokens.client_token_path(self.paths, AGENT))
        done = subprocess.run([sys.executable, "-I", "-S", BRIDGE, AGENT], input=b"",
                              capture_output=True, env=self.env, timeout=10)
        self.assertEqual(done.returncode, 1)
        self.assertIn(b"setup_claude_desktop.py", done.stderr)
        self.assertNotIn(b"wrong", done.stderr)          # never print a token

    def test_a_bad_line_is_a_parse_error(self):
        lines = b"not json\n"
        done = subprocess.run([sys.executable, "-I", "-S", BRIDGE, AGENT], input=lines,
                              capture_output=True, env=self.env, timeout=10)
        self.assertEqual(json.loads(done.stdout)["error"]["code"], -32700)
