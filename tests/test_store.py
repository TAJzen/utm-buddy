import sqlite3
from datetime import datetime
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from src.service import answer_question, shortcut_question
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

    def approve_way(self, *way):
        tip = self.store.suggest_way("STUDENT-1", *way, consent=True)
        self.store.vote(tip, "STUDENT-2", "confirm")
        self.store.vote(tip, "STUDENT-3", "confirm")
        return self.store.moderate(tip, "MODERATOR-1", "approve")

    def at(self, when, question):
        with patch("src.service.malaysia_now", return_value=datetime.fromisoformat(when + "+08:00")):
            return answer_question(question, store=self.store)

    def test_approved_shortcut_changes_the_route_until_it_is_withdrawn(self):
        break_time = "2026-12-28T15:20"
        before = self.at(break_time, "kdse to n28")
        tip = self.store.suggest_way("STUDENT-1", "PLACE_KDSE", "PLACE_KTDI", "Use the forest path.", 7, consent=True)
        self.assertEqual(self.at(break_time, "kdse to n28"), before)  # not checked yet
        self.store.vote(tip, "STUDENT-2", "confirm")
        self.store.vote(tip, "STUDENT-3", "confirm")
        record = self.store.moderate(tip, "MODERATOR-1", "approve")
        after = self.at(break_time, "kdse to n28")
        # The shortcut joins the measured walk from KTDI: 7 + 8 minutes instead of 25.
        self.assertIn("Walk to KTDI, about 7 min. Student tip: Use the forest path.", after["answer"])
        self.assertEqual(after["knowledge_status"], "community_approved")
        self.assertEqual([leg["to_id"] for leg in after["route"]["legs"]], ["PLACE_KTDI", "PLACE_N28"])
        self.assertNotIn("forest path", self.at(break_time, "ktdi to kdse")["answer"])  # words fit one direction
        self.store.withdraw(record, "MODERATOR-1")
        self.assertEqual(self.at(break_time, "kdse to n28"), before)

    def test_shortcut_can_lead_to_a_bus(self):
        self.approve_way("PLACE_KDSE", "PLACE_KTR", "Cut through the car park.", 3)
        reply = self.at("2026-12-28T14:25", "kdse to n28")
        self.assertIn("Student tip: Cut through the car park.", reply["answer"])
        self.assertIn("Get off at FKT (N01)", reply["answer"])
        self.assertEqual(reply["knowledge_status"], "official")
        self.assertIn("Student shortcut", " ".join(source["title"] for source in reply["sources"]))

    def test_advice_without_minutes_is_added_to_that_trip_only(self):
        self.approve_way("PLACE_KDSE", "PLACE_N28", "Take Bus G from KTR, it is less uphill.")
        self.assertIn("Student tip: Take Bus G from KTR", self.at("2026-12-28T08:02", "kdse to n28")["answer"])
        self.assertNotIn("Student tip", self.at("2026-12-28T08:02", "kdse to library")["answer"])

    def test_slower_tip_is_not_used(self):
        before = self.at("2026-12-28T08:02", "cp to library")
        self.approve_way("PLACE_CP", "PLACE_PSZ", "Go around the lake.", 20)
        self.assertEqual(self.at("2026-12-28T08:02", "cp to library"), before)

    def test_bad_ways_are_refused(self):
        for way in (("PLACE_KDSE", "PLACE_KDSE", "Same place", 3), ("PLACE_KDSE", "PLACE_MARS", "Fly there", 3),
                    ("PLACE_KDSE", "PLACE_N28", "hm", 3), ("PLACE_KDSE", "PLACE_N28", "Run very fast", 0),
                    ("PLACE_KDSE", "PLACE_N28", "Run very fast", 2.5), (["x"], "PLACE_N28", "Run very fast", 2)):
            with self.subTest(way=way), self.assertRaises((RuleError, TypeError)):
                self.store.suggest_way("STUDENT-1", *way, consent=True)
        with self.assertRaisesRegex(RuleError, "agree"):
            self.store.suggest_way("STUDENT-1", "PLACE_KDSE", "PLACE_N28", "Use the stairs", 3)

    def test_the_chat_asks_about_the_longest_walk(self):
        reply = self.at("2026-12-28T14:20", "ktdi to n28")
        ask = shortcut_question("ktdi to n28", reply, self.store)
        self.assertEqual(ask["question"], "Do you know a quicker walk from KTDI to N28?")
        self.approve_way("PLACE_KTDI", "PLACE_N28", "Use the back stairs.", 5)
        ask = shortcut_question("ktdi to n28", self.at("2026-12-28T14:20", "ktdi to n28"), self.store)
        self.assertEqual(ask["question"], "Do you know a quicker way?")
        self.assertIsNone(shortcut_question("hello", self.at("2026-12-28T14:20", "hello"), self.store))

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
