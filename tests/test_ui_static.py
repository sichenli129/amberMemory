"""The Control UI's page files: a strict Content-Security-Policy, no HTML
built from strings, nothing loaded from the network, licenses kept."""

import os
import re
import unittest

STATIC = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                      "amber_memory", "ui", "static")


def _read(*parts):
    with open(os.path.join(STATIC, *parts), encoding="utf-8") as fh:
        return fh.read()


def _own_scripts():
    folder = os.path.join(STATIC, "js")
    return {name: _read("js", name) for name in sorted(os.listdir(folder)) if name.endswith(".js")}


class PageSafetyTests(unittest.TestCase):
    def test_the_policy_allows_only_local_files(self):
        html = _read("index.html")
        policy = re.search(r'http-equiv="Content-Security-Policy"\s+content="([^"]+)"', html)
        self.assertIsNotNone(policy)
        rules = dict(part.strip().split(" ", 1) for part in policy.group(1).split(";"))
        self.assertEqual(rules["default-src"], "'none'")
        self.assertEqual(rules["script-src"], "'self'")
        self.assertEqual(rules["connect-src"], "'none'")
        for value in rules.values():
            self.assertNotIn("unsafe", value)
            self.assertNotIn("http", value)

    def test_no_inline_script_or_event_attributes(self):
        html = _read("index.html")
        self.assertEqual(re.findall(r"<script(?![^>]*\bsrc=)[^>]*>", html), [])
        self.assertEqual(re.findall(r"\son[a-z]+=", html), [])

    def test_scripts_never_turn_text_into_html_or_code(self):
        banned = re.compile(r"innerHTML|outerHTML|insertAdjacentHTML|document\.write|"
                            r"\beval\s*\(|new\s+Function|setTimeout\(\s*['\"`]|DOMParser|"
                            r"createContextualFragment|srcdoc")
        for name, text in _own_scripts().items():
            self.assertIsNone(banned.search(text), name)

    def test_every_script_the_page_names_exists_and_nothing_is_remote(self):
        html = _read("index.html")
        for src in re.findall(r'<(?:script|link)[^>]+(?:src|href)="([^"]+)"', html):
            self.assertFalse(re.match(r"[a-z]+:", src), src)
            self.assertTrue(os.path.exists(os.path.join(STATIC, *src.split("/"))), src)
        urls = re.compile(r"https?://(?!www\.w3\.org/2000/svg)")
        for name, text in _own_scripts().items():
            self.assertIsNone(urls.search(text), name)
        self.assertIsNone(re.search(r"url\((?!\s*[\"']?data:)", _read("app.css")))
        self.assertIsNone(re.search(r"@import|url\((?!\s*[\"']?data:)",
                                    _read("vendor", "tabler", "tabler.min.css")))

    def test_vendored_files_keep_their_licenses(self):
        for folder in ("tabler", "tabler-icons"):
            text = _read("vendor", folder, "LICENSE")
            self.assertIn("MIT License", text)
            self.assertIn("Permission is hereby granted", text)
        self.assertIn("Tabler v1.7.5", _read("vendor", "tabler", "tabler.min.css")[:300])
        self.assertIn("MIT", _read("js", "icons.js")[:200])


if __name__ == "__main__":
    unittest.main()
