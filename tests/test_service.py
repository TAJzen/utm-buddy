import unittest
from datetime import datetime
from unittest.mock import patch

from src.replies import say
from src.service import answer_question


class TestService(unittest.TestCase):
    def setUp(self):
        # Route answers follow the clock, so tests use a fixed Monday morning.
        clock = patch("src.service.malaysia_now", return_value=datetime.fromisoformat("2026-12-28T08:25+08:00"))
        clock.start()
        self.addCleanup(clock.stop)

    def test_source_backed_faq_uses_the_shared_response_contract(self):
        result = answer_question("Who manages the campus shuttle service?")
        self.assertEqual(set(result), {
            "status", "answer", "reply_language", "sources", "knowledge_status",
            "route", "gap_task_id",
        })
        self.assertEqual(result["status"], "answered")
        self.assertIn("UTM Fleet", result["answer"])
        self.assertEqual(result["knowledge_status"], "official")
        self.assertEqual(set(result["sources"][0]), {"title", "url", "checked_at"})

    def test_route_joins_bus_and_walk(self):
        for question, language in (("Kolej Perdana to library by bus", "en"), ("Nak pergi library from KDSE", "ms")):
            with self.subTest(question=question):
                result = answer_question(question)
                self.assertEqual(result["status"], "answered")
                self.assertIn(say("route_walk", language).format(to="PSZ library", minutes=5), result["answer"])
                self.assertEqual({leg["mode"] for leg in result["route"]["legs"]}, {"bus", "walk"})
                self.assertEqual(result["sources"][-1]["title"], "Google Maps")

    def test_route_with_unknown_destination_asks_for_clarification(self):
        result = answer_question("How do I go from KDSE to the aquarium?")
        self.assertEqual(result["status"], "clarify")
        self.assertEqual(result["answer"], "Where do you want to go?")
        self.assertIsNone(result["route"])
        self.assertIsNone(result["gap_task_id"])

    def test_mandarin_route_is_understood_and_answered_in_mandarin(self):
        result = answer_question("怎么从计算机学院去图书馆？")
        self.assertEqual(result["status"], "answered")
        self.assertTrue(result["answer"].startswith("步行到 PSZ library"))
        self.assertEqual(result["reply_language"], "zh")

    def test_route_with_alternative_origins_asks_only_for_the_start(self):
        result = answer_question("Nak pergi library from KDSE or KTDI")
        self.assertEqual(result["status"], "clarify")
        self.assertEqual(result["answer"], say("ask_origin", "ms"))

    def test_unverified_food_comparison_returns_a_fallback(self):
        result = answer_question("Are there vegetarian meals at Arked Cengal and Arked Meranti?")
        self.assertEqual(result["status"], "fallback")
        self.assertEqual(result["sources"], [])

    def test_food_comparison_asks_for_the_unknown_place(self):
        result = answer_question("Are there vegetarian meals at Arked Meranti and the sports hall?")
        self.assertEqual(result["status"], "clarify")
        self.assertEqual(result["answer"], "What's the name of the other campus location?")

    def test_unverified_meal_price_returns_a_fallback(self):
        result = answer_question("Are there vegan lunches at Arked Cengal and are they cheap?")
        self.assertEqual(result["status"], "fallback")
        self.assertEqual(result["sources"], [])
