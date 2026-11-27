"""Shared helper for the Control UI tests: a fresh database in a temporary
runtime folder and a bridge to call actions the way the page does.

Not collected by unittest discovery (file name does not start with `test`)."""

from amber_memory.ui.backend import Backend
from amber_memory.ui.bridge import make_bridge
from tests.clikit import CliTestBase


class UiTestBase(CliTestBase):
    def setUp(self):
        super().setUp()
        self.run_cli("init")
        self.backend = Backend(self.paths)
        self.bridge = make_bridge(self.backend)

    def call(self, name, *args):
        """The data of a successful call; fails the test otherwise."""
        answer = self.bridge.call(name, list(args))
        self.assertTrue(answer["ok"], answer)
        return answer["data"]

    def fails(self, name, *args) -> str:
        answer = self.bridge.call(name, list(args))
        self.assertFalse(answer["ok"], answer)
        return answer["error"]

    def add(self, text, day=None, private_to=None):
        preview = self.call("preview_add", text, day, private_to)
        return self.call("confirm_add", preview["token"])["id"]
