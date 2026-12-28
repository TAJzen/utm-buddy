import sqlite3
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from src.service import answer_question
from src.store import RuleError, Store, redact

QUESTION = "Can I get a snack near the sports hall?"


class TestStore(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.store = Store(Path(self.tmp.name) / "test.db")

    def ask(self, question=QUESTION):
        return answer_question(question, store=self.store)

    def tip(self):
        gap = self.ask()["gap_task_id"]
        return self.store.contribute(gap, "STUDENT-1", "The kiosk beside it sells buns.", consent=True)

    def test_missing_answer_is_saved_and_repeats_are_merged(self):
        first = self.ask()
        self.assertEqual(first["status"], "fallback")
        self.assertTrue(first["gap_task_id"])
        reopened = Store(self.store.path)
        self.assertEqual(answer_question(QUESTION, store=reopened)["gap_task_id"], first["gap_task_id"])
        self.assertEqual([g["times_asked"] for g in reopened.overview()["gaps"]], [2])

    def test_only_missing_campus_facts_are_saved(self):
        for question in ("When does PSZ open?", "Check my CGPA", "Take me to FC", "hello", ""):
            with self.subTest(question=question):
                self.assertIsNone(self.ask(question)["gap_task_id"])
        self.assertEqual(self.store.overview()["gaps"], [])

    def test_private_details_are_removed(self):
        text = redact("I am A24CS1234, mail me@example.com or 012-345 6789")
        self.assertEqual(text, "I am [matric number], mail [email] or [number]")

    def test_storage_failure_does_not_block_the_reply(self):
        with patch.object(self.store, "_db", side_effect=sqlite3.OperationalError("locked")):
            result = self.ask()
        self.assertEqual((result["status"], result["gap_task_id"]), ("fallback", None))

    def test_full_approval_then_withdrawal(self):
        tip = self.tip()
        with self.assertRaisesRegex(RuleError, "needs 2"):
            self.store.moderate(tip, "MODERATOR-1", "approve")
        self.store.vote(tip, "STUDENT-2", "confirm")
        self.assertEqual(self.ask()["status"], "fallback")
        self.store.vote(tip, "STUDENT-3", "confirm")
        record = self.store.moderate(tip, "MODERATOR-1", "approve")
        result = self.ask()
        self.assertEqual(result["knowledge_status"], "community_approved")
        self.assertIn("buns", result["answer"])
        self.store.withdraw(record, "MODERATOR-1")
        self.assertEqual(self.ask()["status"], "fallback")

    def test_review_rules(self):
        tip = self.tip()
        with self.assertRaisesRegex(RuleError, "own tip"):
            self.store.vote(tip, "STUDENT-1", "confirm")
        self.store.vote(tip, "STUDENT-2", "confirm")
        with self.assertRaisesRegex(RuleError, "already checked"):
            self.store.vote(tip, "STUDENT-2", "confirm")
        with self.assertRaisesRegex(RuleError, "Only a moderator"):
            self.store.moderate(tip, "STUDENT-3", "approve")
        self.store.vote(tip, "STUDENT-3", "dispute")
        with self.assertRaisesRegex(RuleError, "disputed"):
            self.store.moderate(tip, "MODERATOR-1", "approve")

    def test_tip_needs_consent_and_an_allowed_topic(self):
        gap = self.ask()["gap_task_id"]
        with self.assertRaisesRegex(RuleError, "agree"):
            self.store.contribute(gap, "STUDENT-1", "The kiosk sells buns.")
        with self.assertRaisesRegex(RuleError, "http"):
            self.store.contribute(gap, "STUDENT-1", "The kiosk sells buns.", "javascript:alert(1)", True)
        fact = self.ask("Can students borrow a laptop from the main library?")["gap_task_id"]
        with self.assertRaisesRegex(RuleError, "official UTM source"):
            self.store.contribute(fact, "STUDENT-1", "Yes, they can do that.", consent=True)


if __name__ == "__main__":
    unittest.main()
