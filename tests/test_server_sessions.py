"""SessionBook: previous message and memories given, per session, in RAM."""

import unittest

from amber_memory.server.sessions import SessionBook


class Clock:
    def __init__(self):
        self.now = 0.0

    def __call__(self):
        return self.now


class SessionBookTests(unittest.TestCase):
    def test_previous_message_and_given_ids_are_per_session(self):
        book = SessionBook()
        self.assertIsNone(book.previous("a"))
        book.record_message("a", "first")
        book.record_message("b", "other")
        book.record_given("a", ["m1", "m2"])
        self.assertEqual(book.previous("a"), "first")
        self.assertEqual(book.previous("b"), "other")
        self.assertEqual(book.given("a"), {"m1", "m2"})
        self.assertEqual(book.given("b"), set())

    def test_sessions_expire_and_the_count_is_bounded(self):
        clock = Clock()
        book = SessionBook(clock=clock, ttl=100, max_sessions=3)
        book.record_message("old", "x")
        clock.now = 150
        self.assertIsNone(book.previous("old"))           # expired
        for name in "abcd":
            book.record_message(name, name)
        self.assertEqual(book.count(), 3)
        self.assertIsNone(book.previous("a"))             # oldest dropped


if __name__ == "__main__":
    unittest.main()
