import json
import re
import unittest
from collections import Counter

from src.answers import AnswerBank
from src.faq import FaqService
from src.replies import REPLIES
from src.service import answer_question

DATA = json.loads(REPLIES.read_text(encoding="utf-8"))
LANGUAGES = ("ms", "zh", "id")
# Contacts, prices, times, block codes and links must be identical in every language.
FACTS = re.compile(r"[\w.-]+@[\w.-]+[a-z]|[a-z]+(?:\.[a-z]+)+(?:/[a-z]+)?|RM\d+|[A-Z]+\d+|\d+(?:[:/-]\d+)*")


def facts(text):
    return Counter(FACTS.findall(re.sub(r"(\d) 点", r"\1", text)))


class TestReplies(unittest.TestCase):
    def test_every_answer_has_every_language_with_the_same_facts(self):
        records = [record for record, _, _ in AnswerBank().records]
        for record in records:
            english = record["answer"]
            for language in LANGUAGES:
                with self.subTest(record=record["id"], language=language):
                    translated = DATA["answers"][record["id"]][language]
                    self.assertEqual(facts(translated), facts(english))
        ids = {r["id"] for r in records} | set(FaqService().records)
        self.assertEqual(set(DATA["answers"]), ids)

    def test_every_message_has_every_language(self):
        for key, texts in DATA["messages"].items():
            with self.subTest(key=key):
                self.assertEqual(set(texts), {"en", *LANGUAGES})

    def test_reply_follows_the_question_language(self):
        cases = {
            "en": ("When does PSZ open?", "Where is the clinic?", "Check my grades", "Take me to FC"),
            "ms": ("PSZ buka pukul berapa?", "Klinik kampus di mana?", "Bayarkan yuran saya", "Nak pergi FC"),
            "zh": ("图书馆几点开门？", "校医务室在哪里？", "帮我写作业", "怎么去计算机学院？"),
            "id": ("Kapan PSZ buka?", "Di mana kantor UTM International?", "Bisa kerjakan tugas saya?", "Mau pergi ke FC"),
        }
        for language, questions in cases.items():
            for question in questions:
                with self.subTest(question=question):
                    self.assertEqual(answer_question(question)["reply_language"], language)

    def test_chosen_language_wins_and_english_original_is_available(self):
        question = "PSZ buka pukul berapa?"
        self.assertTrue(answer_question(question, "zh")["answer"].startswith(DATA["answers"]["LIB-HOURS"]["zh"]))
        self.assertTrue(answer_question(question, "en")["answer"].startswith("The main library"))

    def test_untranslated_record_falls_back_to_english(self):
        from src.replies import translate_answer

        self.assertEqual(translate_answer({"id": "NEW", "answer": "Hi"}, "ms"), ("Hi", "en"))


if __name__ == "__main__":
    unittest.main()
