"""Short forms, slang, typos, swearing and feelings, in the way students really type."""

import tempfile
import unittest
from pathlib import Path

from src import forum
from src.service import answer_question
from src.slang import feeling, is_greeting, is_thanks, swears, tidy
from src.store import Store


class TestSlang(unittest.TestCase):
    def test_short_forms_become_full_words(self):
        for typed, full in {
            "mcm mne nk g n28 dr kdse": "macam mana nak pergi n28 dari kdse",
            "sv fyp pk nk pilih sape": "supervisor fyp fikir nak pilih siapa",
            "klinik bukak x arini": "klinik buka tak hari ini",
            "xleh login": "tak boleh login",
            "whre is teh libarryyyy": "where is the library",
            "gmn cara ke cp dr ktdi": "gimana cara ke cp dari ktdi",
            "faculty ofis open anot now": "faculty office open now",
            "圖書館在哪裡": "图书馆在哪里",
            "忘记密码了咋办": "忘记密码了怎么办",
            "kdse去图书馆": "从kdse去图书馆",
        }.items():
            with self.subTest(typed=typed):
                self.assertEqual(tidy(typed), full)

    def test_clear_messages_are_left_alone(self):
        for text in (
            "Where is the library?", "can i repeat a B- course", "Who is Dr Azizah?", "Email me at nk@utm.my",
            "bus g", "Which week is week2?", "There are three cafes near the mosque", "How do I make a complaint?",
            "Di mana perpustakaan?", "Di mana saya bisa makan?", "图书馆在哪里？", "操场在哪里？",
        ):
            with self.subTest(text=text):
                self.assertEqual(tidy(text), text)

    def test_messy_messages_get_the_right_answer(self):
        for text, language, expected in (
            ("weh library bukak pkul brp", "ms", "8 pagi"),
            ("liberry opn wat tym", "en", "8 am"),
            ("perpus buka jam brp", "id", "8 pagi"),
            ("intern brp kredit", "ms", "12 kredit"),
            ("can drop subj anot", "en", "drop a course"),
            ("sy demam ni nk g mne", "ms", "PKU"),
            ("校园网连不上 烦死了", "zh", "UTMID"),
            ("钱包不见了", "zh", "保安"),
        ):
            with self.subTest(text=text):
                reply = answer_question(text)
                self.assertEqual((reply["status"], reply["reply_language"]), ("answered", language))
                self.assertIn(expected, reply["answer"])

    def test_messy_trips_find_both_places(self):
        for text in ("mcm mne nk g n28 dr kdse", "bro kdse nk g n28 camne", "kdse to n28 how 2 go ah", "kdse去n28酱走"):
            with self.subTest(text=text):
                legs = answer_question(text)["route"]["legs"]
                self.assertTrue(legs)
                self.assertEqual(legs[0]["from_id"], "PLACE_KDSE")

    def test_feelings(self):
        for text, expected in {
            "wifi mcm sial": "angry", "where the fuck is the library": "angry", "傻逼机器人": "angry", "geram gile": "angry",
            "nk nangis": "sad", "我emo了": "sad", "homesik sgt": "sad", "stress gile": "stressed", "好累": "stressed",
            "wifi lemot": None, "wifi down": None, "library buka?": None, "操场在哪里": None,
        }.items():
            with self.subTest(text=text):
                self.assertEqual(feeling(text), expected)

    def test_real_animals_are_not_swearing(self):
        self.assertFalse(swears("ada anjing liar dekat kdse"))
        self.assertFalse(swears("ada babi dekat cafe ke, halal tak"))
        self.assertTrue(swears("purse kena curi babi"))

    def test_angry_question_is_answered_kindly_and_never_repeats_the_swearing(self):
        reply = answer_question("where the fuck is the library")
        self.assertTrue(reply["answer"].startswith("That sounds frustrating."))
        self.assertIn("PSZ", reply["answer"])
        self.assertNotIn("fuck", reply["answer"])
        self.assertIn("frustrating", answer_question("useless bot")["answer"])

    def test_sad_message_gets_support(self):
        for text in ("nk nangis dah", "im so burntout fml", "破防了家人们", "cape bgt sm kuliah"):
            with self.subTest(text=text):
                self.assertIn("999", answer_question(text)["answer"])

    def test_danger_in_slang_gets_urgent_help(self):
        for text in ("i want to kms", "wanna unalive myself", "x nk hidup dah", "dh xde sebab nk hidup", "rase cam nk bunuh diri",
                     "pengen mati aja", "活着没意思", "不想活了", "lapar nak mati tapi nk bunuh diri"):
            with self.subTest(text=text):
                self.assertIn("03-7627 2929", answer_question(text)["answer"])

    def test_figures_of_speech_are_not_danger(self):
        for text in ("lapar nak mati", "笑死我了", "panas gila nak mampus", "how many kms to JB", "it is 5 kms away"):
            with self.subTest(text=text):
                self.assertNotIn("7627", answer_question(text)["answer"])

    def test_thanks_and_hello(self):
        for text in ("tq bro", "tqvm", "谢啦", "mekasih", "ok thanks"):
            self.assertTrue(is_thanks(text), text)
        for text in ("weh", "assalamualaikum bro", "yo", "在吗"):
            self.assertTrue(is_greeting(text), text)
        self.assertFalse(is_thanks("thanks but where is the library"))
        self.assertFalse(is_thanks("ok"))

    def test_other_students_never_see_swearing_or_feelings(self):
        with tempfile.TemporaryDirectory() as folder:
            store = Store(Path(folder) / "test.db")
            answer_question("sial la bot ni", store=store)
            answer_question("nk nangis dah", store=store)
            self.assertEqual(forum.board(store)["questions"], [])
            answer_question("kt mne nk dobi baju babi", store=store)
            saved = str(forum.board(store))
            self.assertIn("dobi", saved)
            self.assertNotIn("babi", saved)


if __name__ == "__main__":
    unittest.main()
