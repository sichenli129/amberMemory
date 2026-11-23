"""The never-store check: synthetic secrets are found and masked; ordinary
personal facts are not. Every "secret" here is made up."""

import unittest

from amber_memory.writer.never_store import kinds, mask, scan

SECRETS = {
    "api key": ["my key is sk-abcdefghijklmnopqrstuvwx", "ghp_0123456789abcdefghijABCDEFGHIJ",
                "AKIAABCDEFGHIJKLMNOP", "AIzaSyA0123456789abcdefghijklmnopqrstu"],
    "private key": ["-----BEGIN OPENSSH PRIVATE KEY-----"],
    "token": ["Authorization: Bearer abcDEF0123456789xyz", "eyJhbGciOiJIUzI1.eyJzdWIiOiIxMjM0.SflKxwRJ"],
    "password": ["my password is hunter2", "密码是 abc123", "wifi pwd: letmein", "口令：654321"],
    "one-time code": ["验证码 482913", "your verification code is 1234", "OTP: 998877"],
    "card number": ["4111 1111 1111 1111", "5555-5555-5555-4444"],
    "id number": ["身份证 11010519491231002X"],
    "passport number": ["我的护照号是 E12345678", "passport no. G1234567"],
}
SAFE = ["我对青霉素过敏", "我每周跑三次步，一次 10 公里", "The lab server is called tembusu-03",
        "错误码 E1042 表示 embedder key 不匹配", "我的 GitHub 用户名是 amber-dev-42",
        "纪念日是 2026-11-22", "commit 9c74270 fixed the bug", "我的学号后四位我不说",
        "rent is 1200 SGD per month", "1234 5678 9012 3456"]          # last: fails Luhn


class NeverStoreTests(unittest.TestCase):
    def test_every_synthetic_secret_is_found(self):
        for kind, examples in SECRETS.items():
            for text in examples:
                self.assertIn(kind, kinds(text), text)

    def test_ordinary_facts_pass(self):
        for text in SAFE:
            self.assertEqual(scan(text), [], text)

    def test_mask_hides_the_secret_and_keeps_the_rest(self):
        masked = mask("我的验证码 482913，别告诉别人")
        self.assertNotIn("482913", masked)
        self.assertIn("[hidden]", masked)
        self.assertTrue(masked.endswith("别告诉别人"))
        self.assertEqual(mask("plain text"), "plain text")

    def test_bad_input_is_harmless(self):
        self.assertEqual(scan(None), [])
        self.assertEqual(scan(""), [])
        self.assertIsNone(mask(None))


if __name__ == "__main__":
    unittest.main()
