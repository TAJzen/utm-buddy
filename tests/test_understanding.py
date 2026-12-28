"""
Unit & Smoke Tests for src/understanding.py (Python stdlib unittest only)
Run with: python -m tests.test_understanding
"""

import json
import time
import unittest

from src.understanding import INTENT_LABELS, MODEL_STATUS, _fallback_bridge_to_english, understand

EXPECTED_KEYS = {
    "normalised_text",
    "detected_language",
    "reply_language",
    "intent",
    "confidence",
    "origin_id",
    "destination_id",
    "place_id",
    "clarification_needed",
}


class TestUnderstanding(unittest.TestCase):
    def assertContract(self, res: dict) -> None:
        self.assertEqual(set(res.keys()), EXPECTED_KEYS)
        self.assertIn(res["intent"], INTENT_LABELS)
        self.assertIsInstance(res["confidence"], float)
        self.assertGreaterEqual(res["confidence"], 0.0)
        self.assertLessEqual(res["confidence"], 1.0)
        self.assertIsInstance(res["clarification_needed"], bool)

    def test_english_faq(self) -> None:
        res = understand("What are the opening hours for PSZ library?")
        self.assertContract(res)
        self.assertEqual(res["detected_language"], "en")
        self.assertEqual(res["reply_language"], "en")
        self.assertEqual(res["intent"], "faq")
        self.assertEqual(res["place_id"], "PLACE_PSZ")
        self.assertFalse(res["clarification_needed"])

    def test_parking_charges_are_general_faq(self) -> None:
        for question in (
            "How much is the parking fee at Arked Meranti?",
            "Is parking free near the library?",
            "Berapa bayaran parkir di Kolej Perdana?",
        ):
            with self.subTest(question=question):
                result = understand(question)
                self.assertEqual(result["intent"], "faq")
                self.assertFalse(result["clarification_needed"])

    def test_malay_place(self) -> None:
        res = understand("Di mana lokasi Fakulti Komputeran?")
        self.assertContract(res)
        self.assertEqual(res["detected_language"], "ms")
        self.assertEqual(res["reply_language"], "ms")
        self.assertEqual(res["intent"], "place")
        self.assertEqual(res["place_id"], "PLACE_FC")
        self.assertFalse(res["clarification_needed"])

    def test_mandarin_route(self) -> None:
        res = understand("从KDSE到计算机学院怎么去？")
        self.assertContract(res)
        self.assertEqual(res["detected_language"], "zh")
        self.assertEqual(res["reply_language"], "zh")
        self.assertEqual(res["intent"], "route")
        self.assertEqual(res["origin_id"], "PLACE_KDSE")
        self.assertEqual(res["destination_id"], "PLACE_FC")
        self.assertFalse(res["clarification_needed"])

    def test_mixed_language_input(self) -> None:
        res = understand("Where to makan near FC?")
        self.assertContract(res)
        self.assertEqual(res["intent"], "food")
        self.assertEqual(res["place_id"], "PLACE_FC")

    def test_pickup_and_dropoff_phrasing(self) -> None:
        result = understand("Which route takes me out of KTDI and drops me at the library?")
        self.assertEqual(result["intent"], "route")
        self.assertEqual((result["origin_id"], result["destination_id"]), ("PLACE_KTDI", "PLACE_PSZ"))
        self.assertFalse(result["clarification_needed"])

    def test_ferry_and_let_off_assign_endpoints(self) -> None:
        result = understand("Which van ferries me out of KDSE and lets me off beside the library?")
        self.assertEqual(result["intent"], "route")
        self.assertEqual((result["origin_id"], result["destination_id"]), ("PLACE_KDSE", "PLACE_PSZ"))
        self.assertFalse(result["clarification_needed"])

    def test_food_comparison_with_unknown_place_keeps_known_place(self) -> None:
        for question in (
            "Are there vegetarian meals at Arked Meranti and the sports hall?",
            "Any breakfast options near the recreation centre or Kolej Perdana?",
        ):
            with self.subTest(question=question):
                result = understand(question)
                self.assertEqual(result["intent"], "food")
                self.assertIsNotNone(result["place_id"])
                self.assertTrue(result["clarification_needed"])

    def test_food_comparison_does_not_ask_the_student_to_choose_a_place(self) -> None:
        result = understand("Are there vegetarian meals at Arked Cengal and Arked Meranti?")
        self.assertEqual(result["intent"], "food")
        self.assertIsNone(result["origin_id"])
        self.assertIsNone(result["destination_id"])
        self.assertFalse(result["clarification_needed"])

    def test_single_place_dietary_options_and_prices_are_food_questions(self) -> None:
        for question in (
            "Are halal and vegetarian meals available at Arked Cengal?",
            "Are there vegan lunches at Arked Cengal and are they cheap?",
            "What is the price of vegan breakfast near the library?",
        ):
            with self.subTest(question=question):
                result = understand(question)
                self.assertEqual(result["intent"], "food")
                self.assertIsNotNone(result["place_id"])
                self.assertFalse(result["clarification_needed"])

    def test_destination_first_mixed_routes(self) -> None:
        cases = (
            ("Nak pergi library from KDSE", "PLACE_KDSE", "PLACE_PSZ"),
            ("Nak pergi FC by bus from Kolej Perdana", "PLACE_KP", "PLACE_FC"),
            ("Saya di library, mau ke Arked Cengal", "PLACE_PSZ", "PLACE_ARKED_CENGAL"),
            ("要去图书馆，from N28A", "PLACE_N28A", "PLACE_PSZ"),
        )
        for question, origin, destination in cases:
            with self.subTest(question=question):
                result = understand(question)
                self.assertEqual(result["intent"], "route")
                self.assertEqual((result["origin_id"], result["destination_id"]), (origin, destination))

    def test_incomplete_or_ambiguous_route_does_not_guess(self) -> None:
        cases = (
            ("Nak pergi PSZ from Stadium Azman Hashim", None, "PLACE_PSZ"),
            ("How do I get to Arked Cengal?", None, "PLACE_ARKED_CENGAL"),
            ("Nak pergi library from KDSE or KTDI", None, "PLACE_PSZ"),
            ("Nak pergi PSZ dari KDSE atau N28A", None, "PLACE_PSZ"),
            ("Walk from PSZ to KDSE or KTDI", "PLACE_PSZ", None),
            ("Can I walk from Kolej Perdana to KTDI via N28A?", None, None),
        )
        for question, origin, destination in cases:
            with self.subTest(question=question):
                result = understand(question)
                self.assertEqual(result["intent"], "route")
                self.assertEqual((result["origin_id"], result["destination_id"]), (origin, destination))
                self.assertTrue(result["clarification_needed"])

    def test_clear_routes_do_not_need_confirmation(self) -> None:
        cases = (
            ("How do I get to Arked Meranti from the main library?", "PLACE_PSZ", "PLACE_ARKED_MERANTI"),
            ("KDSE to Arked Cengal by bus", "PLACE_KDSE", "PLACE_ARKED_CENGAL"),
            ("Arked Cengal is my starting point, main library is my destination",
             "PLACE_ARKED_CENGAL", "PLACE_PSZ"),
            ("What is the bus between KTDI and Arked Meranti?", "PLACE_KTDI", "PLACE_ARKED_MERANTI"),
            ("Which bus do I board at KTDI to reach Arked Cengal?", "PLACE_KTDI", "PLACE_ARKED_CENGAL"),
        )
        for question, origin, destination in cases:
            with self.subTest(question=question):
                result = understand(question)
                self.assertEqual(result["intent"], "route")
                self.assertEqual((result["origin_id"], result["destination_id"]), (origin, destination))
                self.assertFalse(result["clarification_needed"])

    def test_indonesian_route(self) -> None:
        res = understand("Mau pergi dari KDSE ke Fakulti Komputeran.")
        self.assertContract(res)
        self.assertEqual(res["detected_language"], "id")
        self.assertEqual(res["reply_language"], "id")
        self.assertEqual(res["intent"], "route")
        self.assertEqual(res["origin_id"], "PLACE_KDSE")
        self.assertEqual(res["destination_id"], "PLACE_FC")
        self.assertFalse(res["clarification_needed"])

    def test_reply_language_does_not_change_question_parsing(self) -> None:
        question = "从KDSE到计算机学院怎么去？"
        automatic = understand(question)
        self.assertEqual(understand(question, "en"), dict(automatic, reply_language="en"))

    def test_bridge_keeps_latin_words_and_place_ids_intact(self) -> None:
        text = "kedai dari PLACE_KDSE ke PLACE_FC"
        self.assertEqual(_fallback_bridge_to_english(text, "ms"), "kedai from PLACE_KDSE to PLACE_FC")

    def test_known_canonical_ids_survive_normalisation(self) -> None:
        res = understand("How do I go from place_kdse to place_fc?")
        self.assertEqual((res["origin_id"], res["destination_id"]), ("PLACE_KDSE", "PLACE_FC"))

    def test_manual_language_override_and_bus_preservation(self) -> None:
        res = understand("Does Bus A go to PSZ?", language="ms")
        self.assertContract(res)
        self.assertEqual(res["detected_language"], "en")
        self.assertEqual(res["reply_language"], "ms")
        self.assertIn("BUS_A", res["normalised_text"])
        self.assertIn("PLACE_PSZ", res["normalised_text"])

    def test_unclear_and_ambiguous_input(self) -> None:
        res_ambiguous = understand("Where is Arked?")
        self.assertContract(res_ambiguous)
        self.assertIsNone(res_ambiguous["place_id"])
        self.assertTrue(res_ambiguous["clarification_needed"])

        res_unclear = understand("help me please ???")
        self.assertContract(res_unclear)
        self.assertTrue(res_unclear["clarification_needed"])

    def test_unsupported_input(self) -> None:
        res = understand("Check my semester exam grades and CGPA")
        self.assertContract(res)
        self.assertEqual(res["intent"], "unsupported")
        self.assertIsNone(res["place_id"])

    def test_unknown_location(self) -> None:
        res = understand("How do I go from Kolej Tidak Wujud to Stadium Azman Hashim?")
        self.assertContract(res)
        self.assertIsNone(res["origin_id"])
        self.assertIsNone(res["destination_id"])
        self.assertIsNone(res["place_id"])
        self.assertTrue(res["clarification_needed"])


if __name__ == "__main__":
    print("=== HONEST MODEL STATUS ===")
    print(json.dumps(MODEL_STATUS, indent=2))

    print("\n=== SMOKE SAMPLES ===")
    samples = [
        ("English FAQ", "What are the opening hours for PSZ library?", "auto"),
        ("Malay Place", "Di mana lokasi Fakulti Komputeran?", "auto"),
        ("Mandarin Route", "从KDSE到计算机学院怎么去？", "auto"),
        ("Mixed Language", "Where to makan near FC?", "auto"),
        ("Manual Lang (ms)", "Does Bus A go to PSZ?", "ms"),
        ("Ambiguous", "Where is Arked?", "auto"),
        ("Unclear Input", "help me please ???", "auto"),
        ("Unsupported", "Check my semester exam grades and CGPA", "auto"),
        ("Unknown Location", "How do I go from Kolej Tidak Wujud to Stadium Azman Hashim?", "auto"),
    ]
    for label, text, lang in samples:
        t0 = time.perf_counter()
        out = understand(text, language=lang)
        ms = round((time.perf_counter() - t0) * 1000, 2)
        print(f"[{label}] ({ms} ms) -> {json.dumps(out, ensure_ascii=False)}")

    print("\n=== UNIT TESTS ===")
    unittest.main(verbosity=2)
