import unittest

from src.demo import demonstrate
from src.replies import say


class TestDemo(unittest.TestCase):
    def test_complete_route_exposes_endpoints_without_claiming_a_planner_call(self):
        result = demonstrate("Nak pergi library from KDSE")
        handoff = result["planner_handoff"]
        self.assertTrue(handoff["ready"])
        self.assertEqual(handoff["available_endpoints"], {
            "origin_id": "PLACE_KDSE", "destination_id": "PLACE_PSZ",
        })
        self.assertFalse(handoff["planner_called"])
        self.assertIsNone(handoff["received_by_planner"])
        self.assertEqual(result["service_response"]["status"], "answered")
        self.assertIn("Jalan kaki ke PSZ library", result["student_sees"])

    def test_ambiguous_origin_retains_destination_and_blocks_handoff(self):
        result = demonstrate("Nak pergi library from KDSE or KTDI")
        self.assertFalse(result["planner_handoff"]["ready"])
        self.assertIsNone(result["nlp"]["origin_id"])
        self.assertEqual(result["nlp"]["destination_id"], "PLACE_PSZ")
        self.assertEqual(result["student_sees"], say("ask_origin", "ms"))

    def test_food_and_unsupported_use_real_fallbacks(self):
        for question, intent in (
            ("Are halal and vegetarian meals available at Arked Cengal?", "food"),
            ("Check my exam grades and CGPA", "unsupported"),
        ):
            with self.subTest(intent=intent):
                result = demonstrate(question)
                self.assertEqual(result["nlp"]["intent"], intent)
                self.assertFalse(result["planner_handoff"]["ready"])
                self.assertEqual(result["service_response"]["status"], "fallback")
                self.assertEqual(result["service_response"]["sources"], [])
