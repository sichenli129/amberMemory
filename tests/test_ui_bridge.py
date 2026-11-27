"""The page reaches only Backend.ACTIONS, and only through `call`."""

import unittest

from amber_memory.ui.backend import Backend
from amber_memory.ui.previews import PreviewBook
from amber_memory.owner import OwnerActionError
from tests.uikit import UiTestBase


class BridgeTests(UiTestBase):
    def test_only_call_is_visible_to_pywebview(self):
        names = [n for n in dir(self.bridge) if not n.startswith("_")]
        self.assertEqual(names, ["call"])
        for path in ("_backend", "__class__", "__dict__", "call.__globals__"):
            obj = self.bridge
            try:
                for part in path.split("."):
                    obj = getattr(obj, part)
                reached = obj is not None
            except AttributeError:
                reached = False
            if path != "call.__globals__":
                self.assertFalse(reached, path)

    def test_pywebview_dispatch_cannot_reach_private_names(self):
        def nested(obj, attr_str):           # webview.util's get_nested_attribute
            for attr in attr_str.split("."):
                obj = getattr(obj, attr, None)
                if obj is None:
                    return None
            return obj
        self.assertIsNone(nested(self.bridge, "_backend"))
        self.assertIsNone(nested(self.bridge, "__class__"))
        self.assertIsNone(nested(self.bridge, "__init__"))
        self.assertIsNotNone(nested(self.bridge, "call"))

    def test_unknown_and_private_names_are_refused(self):
        for name in ("_store", "__init__", "_paths", "open", 3, None):
            self.assertEqual(self.bridge.call(name, []),
                             {"ok": False, "error": "Unknown action."})

    def test_bad_arguments_are_a_plain_error(self):
        self.assertEqual(self.fails("status", "extra"), "Bad arguments.")
        self.assertEqual(self.bridge.call("status", "notalist")["error"], "Bad arguments.")

    def test_every_action_exists_and_none_is_owner_only_store_power(self):
        for name in Backend.ACTIONS:
            self.assertTrue(callable(getattr(self.backend, name)), name)
        for forbidden in ("sync_embeddings", "erase_source", "start_over", "upgrade",
                          "prune_backups", "token_new"):
            self.assertNotIn(forbidden, Backend.ACTIONS)


class PreviewBookTests(unittest.TestCase):
    def test_a_token_works_once_for_its_kind_and_expires(self):
        now = [0.0]
        book = PreviewBook(clock=lambda: now[0])
        token = book.put("add", 1)
        with self.assertRaises(OwnerActionError):
            book.take(token, "delete")
        self.assertEqual(book.take(token, "add"), 1)
        with self.assertRaises(OwnerActionError):
            book.take(token, "add")
        late = book.put("add", 2)
        now[0] = 601
        with self.assertRaises(OwnerActionError):
            book.take(late, "add")


if __name__ == "__main__":
    unittest.main()
