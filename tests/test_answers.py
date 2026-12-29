import csv
import re
import unittest

from src.answers import AnswerBank
from src.intent_model import LABELS, MODEL, ROOT, IntentModel, read_training
from src.replies import say
from src.service import answer_question
from src.understanding import _normalise


class TestAnswerBank(unittest.TestCase):
    def test_every_sample_question_finds_its_own_answer(self):
        bank = AnswerBank()
        for record, _, _ in bank.records:
            for question in record["questions"]:
                with self.subTest(question=question):
                    self.assertEqual(bank.find(question, demo=True)["id"], record["id"])

    def test_real_answers_have_sources_and_demo_answers_do_not(self):
        for record, _, _ in AnswerBank().records:
            with self.subTest(record=record["id"]):
                self.assertIn(record["status"], {"official", "demo"})
                self.assertIn(record["intent"], LABELS)
                self.assertEqual(record["status"] == "official", bool(record["source_url"]))

    def test_demo_answers_are_off_by_default_and_labelled_when_on(self):
        question = "What can I eat at Arked Cengal?"
        self.assertEqual(answer_question(question)["status"], "fallback")
        result = answer_question(question, demo_answers=True)
        self.assertTrue(result["answer"].startswith(say("demo_label", "en")))
        self.assertEqual((result["knowledge_status"], result["sources"]), ("synthetic_demo", []))

    def test_real_answer_carries_its_source(self):
        for question in ("When does PSZ open on weekdays?", "图书馆几点关门？", "PSZ buka pukul berapa?"):
            with self.subTest(question=question):
                result = answer_question(question)
                self.assertEqual(result["knowledge_status"], "official")
                self.assertRegex(result["answer"], r"(?s)8.*10.*8.*5")
                self.assertEqual(result["sources"][0]["url"], "https://library.utm.my/contact-us/")

    def test_actions_are_refused_with_guidance_when_it_exists(self):
        self.assertEqual(answer_question("Check my CGPA", demo_answers=True)["answer"], say("scope", "en"))
        guided = answer_question("Renew my library books for me")
        self.assertTrue(guided["answer"].startswith(say("how_to", "en")))

    def test_greeting_gets_a_greeting(self):
        for question in ("hello", "Hi!", "你好"):
            with self.subTest(question=question):
                self.assertEqual(answer_question(question)["status"], "answered")


class TestIntentTraining(unittest.TestCase):
    def test_no_training_question_is_an_evaluation_question(self):
        def key(text):
            return " ".join(re.findall(r"\w+", _normalise(text).casefold()))

        held_out = set()
        for name in ("p3_intent_fresh", "nlp_review", "english_holdout_v2_review", "labelled_questions"):
            with (ROOT / "data" / f"{name}.csv").open(encoding="utf-8", newline="") as source:
                held_out |= {key(r["question"]) for r in csv.DictReader(source) if r.get("split") != "train"}
        self.assertFalse(held_out & {key(text) for text, _ in read_training()})

    def test_saved_model_matches_the_training_data(self):
        fresh, saved = IntentModel.train(read_training()), IntentModel.load(MODEL)
        self.assertEqual(set(fresh.weights), set(saved.weights))
        for question in ("when does xplace open", "food near PLACE_FC", "pay my fees"):
            for label, value in fresh.predict_proba(question).items():
                self.assertAlmostEqual(value, saved.predict_proba(question)[label], places=2)


if __name__ == "__main__":
    unittest.main()
