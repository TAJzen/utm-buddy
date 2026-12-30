"""New slang taught by students, sarcasm, and the checker for real messages."""

import tempfile
import unittest
from pathlib import Path

from src import words
from src.service import answer_question
from src.slang import feeling, sarcasm, tidy
from src.store import RuleError, Store
from src.web import ask
from tests.check_real_messages import read_messages


class TestWords(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.store = Store(Path(folder.name) / "test.db")
        words.prepare(self.store)

    def approve(self, term, meaning):
        word = words.teach(self.store, "STUDENT-1", term, meaning)
        for person in ("STUDENT-2", "STUDENT-3"):
            words.vote(self.store, word, person, "agree")
        words.moderate(self.store, word, "MODERATOR-1", "approve")
        return word

    def test_chat_asks_about_one_new_word(self):
        reply = ask(self.store, {"question": "where can i skibidi on campus"})
        self.assertEqual(reply["ask_word"]["term"], "skibidi")
        for text in ("where is the library", "Ali nak pergi mana", "asdf qwer zxcv", "nk nangis dah"):
            with self.subTest(text=text):
                self.assertIsNone(ask(self.store, {"question": text})["ask_word"])

    def test_checked_word_is_understood_until_taken_down(self):
        self.assertNotIn("PSZ", ask(self.store, {"question": "where is the bukuverse"})["answer"])
        word = self.approve("bukuverse", "library")
        self.assertIn("PSZ", ask(self.store, {"question": "Where is the BUKUVERSE"})["answer"])
        words.moderate(self.store, word, "MODERATOR-1", "withdraw")
        self.assertNotIn("PSZ", ask(self.store, {"question": "where is the bukuverse"})["answer"])

    def test_new_chinese_word(self):
        self.approve("书书屋", "图书馆")
        self.assertIn("PSZ", ask(self.store, {"question": "书书屋在哪里"})["answer"])

    def test_unchecked_word_changes_nothing(self):
        word = words.teach(self.store, "STUDENT-1", "bukuverse", "library")
        self.assertEqual(words.in_full(self.store, "bukuverse"), "bukuverse")
        with self.assertRaises(RuleError):
            words.moderate(self.store, word, "MODERATOR-1", "approve")
        with self.assertRaises(RuleError):
            words.vote(self.store, word, "STUDENT-1", "agree")
        with self.assertRaises(RuleError):
            words.moderate(self.store, word, "STUDENT-2", "approve")
        words.vote(self.store, word, "STUDENT-2", "agree")
        words.vote(self.store, word, "STUDENT-3", "agree")
        words.vote(self.store, word, "STUDENT-4", "disagree")
        with self.assertRaises(RuleError):
            words.moderate(self.store, word, "MODERATOR-1", "approve")

    def test_known_words_swearing_and_symbols_are_refused(self):
        for term, meaning in (("library", "toilet"), ("kdse", "ktdi"), ("suicide", "party"), ("two words", "x y"),
                              ("rizzler", "fuck"), ("rizzler", "<b>hi</b>"), ("rizzler", "rizzler"), ("rizzler", "x" * 41)):
            with self.subTest(term=term, meaning=meaning), self.assertRaises(RuleError):
                words.teach(self.store, "STUDENT-1", term, meaning)

    def test_same_meaning_from_another_student_counts_as_a_check(self):
        first = words.teach(self.store, "STUDENT-1", "bukuverse", "library")
        self.assertEqual(words.teach(self.store, "STUDENT-2", "Bukuverse", "Library"), first)
        self.assertEqual(words.board(self.store)[0]["agrees"], 1)


class TestSarcasm(unittest.TestCase):
    def test_praise_next_to_a_problem(self):
        for text in ("wow great, the bus is late again", "bus lambat lagi, terbaik la", "thanks for nothing",
                     "love it when the wifi is down during exam", "真棒，又断网了", "pandai sangat la bot ni", "nice 🙄"):
            with self.subTest(text=text):
                self.assertTrue(sarcasm(text))
                self.assertEqual(feeling(text), "angry")
        self.assertIn("frustrating", answer_question("wow great, wifi down again")["answer"])

    def test_real_praise_is_taken_at_its_word(self):
        for text in ("great, thanks!", "Terbaik bang", "呵呵，知道了", "great the wifi is working again", "sorry im late, great party",
                     "Great! Is the library down the road?", "bus is never late, great service", "the food is great but the bus is late"):
            with self.subTest(text=text):
                self.assertFalse(sarcasm(text))


class TestRealMessages(unittest.TestCase):
    def test_words_found_in_real_texts(self):
        for typed, full in {"library open 2nite?": "library open tonight?", "i am goin to n28": "i am going to n28",
                            "wat time is lect today": "what time is lecture today", "jap food near kdse": "japanese food near kdse",
                            "u got class": "you got class"}.items():
            with self.subTest(typed=typed):
                self.assertEqual(tidy(typed), full)

    def test_checker_takes_out_people(self):
        chat = ("29/12/2026, 10:01 pm - Messages and calls are end-to-end encrypted.\n"
                "29/12/2026, 10:02 pm - Ali Hassan: mne library\nyg baru\n"
                "[29/12/26, 10:03:11] 小明: hassan call me 012-345 6789\n"
                "29/12/2026, 10:04 pm - Ali Hassan: <Media omitted>\n"
                "29/12/2026, 10:05 pm - Ali Hassan: 小明 bus lambat\n")
        self.assertEqual(read_messages(chat), ["mne library yg baru", "[name] call me [number]", "[name] bus lambat"])
        self.assertEqual(read_messages("mne library\nbus lmbt\n"), ["mne library", "bus lmbt"])


if __name__ == "__main__":
    unittest.main()
