import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from src.faq import DEFAULT_SEED, FaqService


class TestFaq(unittest.TestCase):
    def test_official_faq_has_a_source(self):
        result = FaqService().answer_question("Who manages the campus shuttle service?")
        self.assertEqual(result["status"], "answered")
        self.assertEqual(result["knowledge_status"], "official")
        self.assertEqual(result["sources"][0]["title"], "Campus Shuttle Services and Transport")
        self.assertTrue(result["sources"][0]["checked_at"])

    def test_missing_live_information_and_unsupported_question_fall_back(self):
        service = FaqService()
        for question in ("When does the campus shuttle arrive?", "Check my exam grades and CGPA"):
            with self.subTest(question=question):
                result = service.answer_question(question)
                self.assertEqual(result["status"], "fallback")
                self.assertEqual(result["sources"], [])
                self.assertIsNone(result["gap_task_id"])

    def test_pending_and_disputed_records_are_excluded(self):
        records = json.loads(DEFAULT_SEED.read_text(encoding="utf-8"))
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "seed.json"
            target = next(record for record in records if record["id"] == "KB-003")
            for status in ("pending", "disputed"):
                with self.subTest(status=status):
                    target["status"] = status
                    path.write_text(json.dumps(records), encoding="utf-8")
                    result = FaqService(path).answer_question("Who manages the campus shuttle service?")
                    self.assertNotEqual(result["status"], "answered")

    def test_invalid_input_and_chosen_language(self):
        service = FaqService()
        for question in ("", "x" * 501, None):
            self.assertEqual(service.answer_question(question)["status"], "clarify")
        result = service.answer_question("Who manages the campus shuttle service?", "ms")
        self.assertEqual(result["status"], "answered")
        self.assertEqual(result["reply_language"], "ms")
