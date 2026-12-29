import sqlite3
import unittest
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from src import forum
from src.replies import say
from src.service import answer_question
from src.store import RuleError, Store

QUESTION = "Where can I fix my laptop screen?"
LABEL = say("suggestion_label", "en")


class TestForum(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.store = Store(Path(self.tmp.name) / "test.db")
        clock = patch("src.service.malaysia_now", return_value=datetime.fromisoformat("2026-12-28T10:00+08:00"))
        clock.start()
        self.addCleanup(clock.stop)

    def ask(self, question=QUESTION, **options):
        return answer_question(question, store=self.store, **options)

    def reply(self, content="The repair shop beside Arked Meranti does it.", person="STUDENT-1", gap=None):
        gap = gap or self.ask()["gap_task_id"]
        return gap, forum.reply_to(self.store, gap, person, content, consent=True)

    def agree(self, reply, *people, decision="agree"):
        for person in people:
            forum.react(self.store, reply, person, decision)

    def test_unknown_question_goes_to_students_with_help_for_now(self):
        result = self.ask()
        self.assertEqual(result["status"], "fallback")
        self.assertTrue(result["gap_task_id"])
        self.assertIn(say("asked_students", "en"), result["answer"])
        self.assertIn("07-", result["answer"])  # Someone to contact now.
        self.assertEqual([q["question"] for q in forum.board(self.store)["questions"]], [QUESTION])

    def test_reply_becomes_a_marked_suggestion_after_three_students(self):
        _, reply = self.reply()
        self.assertEqual(self.ask()["status"], "fallback")
        self.agree(reply, "STUDENT-2")
        self.assertIn(say("early_reply", "en"), self.ask()["answer"])
        self.agree(reply, "STUDENT-3")
        result = self.ask("where to fix a laptop screen")
        self.assertEqual((result["status"], result["knowledge_status"]), ("answered", None))
        self.assertTrue(result["answer"].startswith(LABEL))
        self.assertEqual(result["sources"][0]["title"], "3 students agree")
        self.assertIn(say("suggestion_label", "ms"), self.ask(language="ms")["answer"])

    def test_a_similar_answer_counts_as_agreeing(self):
        gap, first = self.reply()
        _, second = self.reply("the repair shop beside arked meranti does it!", "STUDENT-2", gap)
        self.assertEqual(first, second)
        self.assertEqual(len(forum.board(self.store)["questions"][0]["replies"]), 1)

    def test_disagreement_holds_a_suggestion_back(self):
        _, reply = self.reply()
        self.agree(reply, "STUDENT-2", "STUDENT-3")
        self.agree(reply, "STUDENT-4", decision="disagree")
        self.assertEqual(self.ask()["status"], "fallback")
        self.agree(reply, "STUDENT-4")  # Changed their mind.
        self.assertEqual(self.ask()["status"], "answered")

    def test_other_questions_do_not_get_the_suggestion(self):
        _, reply = self.reply()
        self.agree(reply, "STUDENT-2", "STUDENT-3")
        for question in ("How much is a laptop screen?", "Where can I fix my bicycle?", "Where can I fix my laptop screen near KTDI?"):
            with self.subTest(question=question):
                self.assertNotIn("repair shop", self.ask(question)["answer"])

    def test_official_answer_stays_first(self):
        gap = forum.ask_students(self.store, "Where can I print my notes?")
        _, reply = self.reply("The shop at Arked Cengal prints for 10 sen.", gap=gap)
        self.agree(reply, "STUDENT-2", "STUDENT-3")
        result = self.ask("Where can I print my notes?")
        self.assertEqual(result["knowledge_status"], "official")
        self.assertLess(result["answer"].index("Library"), result["answer"].index(LABEL))
        self.assertIn("10 sen", result["answer"])

    def test_sensitive_questions_stay_out_of_the_forum(self):
        for question in ("someone is harassing me", "I want to die", "I have a fever, what medicine?"):
            with self.subTest(question=question), self.assertRaisesRegex(RuleError, "trained staff"):
                forum.ask_students(self.store, question)

    def test_rules(self):
        gap, reply = self.reply()
        for action, message in (
            (lambda: self.reply("Another answer entirely", gap=gap), "already answered"),
            (lambda: self.agree(reply, "STUDENT-1"), "your own"),
            (lambda: self.agree(reply, "MODERATOR-1"), "Only a contributor"),
            (lambda: self.agree(reply, "STUDENT-2", decision="maybe"), "agree or disagree"),
            (lambda: forum.reply_to(self.store, gap, "STUDENT-2", "No consent here"), "agree to share"),
            (lambda: forum.moderate_reply(self.store, reply, "STUDENT-2", "approve"), "Only a moderator"),
            (lambda: forum.moderate_reply(self.store, reply, "MODERATOR-1", "approve"), "needs 3"),
            (lambda: forum.ask_students(self.store, "hm"), "5 to 300"),
        ):
            with self.subTest(message=message), self.assertRaisesRegex(RuleError, message):
                action()

    def test_private_details_are_removed(self):
        gap, _ = self.reply("Ask Ali at 012-345 6789")
        self.assertEqual(forum.board(self.store)["questions"][0]["replies"][0]["content"], "Ask Ali at [number]")

    def test_moderator_approves_hides_and_withdraws(self):
        _, reply = self.reply()
        self.agree(reply, "STUDENT-2", "STUDENT-3")
        record = forum.moderate_reply(self.store, reply, "MODERATOR-1", "approve")
        self.assertEqual(self.ask()["knowledge_status"], "community_approved")
        self.assertEqual(len(forum.board(self.store)["approved"]), 1)
        self.store.withdraw(record, "MODERATOR-1")
        self.assertEqual(self.ask()["status"], "fallback")
        _, other = self.reply("Try the shop at Taman U.", "STUDENT-4")
        self.agree(other, "STUDENT-2", "STUDENT-3")
        forum.moderate_reply(self.store, other, "MODERATOR-1", "hide")
        self.assertEqual(self.ask()["status"], "fallback")

    def test_storage_failure_does_not_block_the_reply(self):
        with patch.object(self.store, "_db", side_effect=sqlite3.OperationalError("locked")):
            self.assertEqual(self.ask()["status"], "fallback")


if __name__ == "__main__":
    unittest.main()
