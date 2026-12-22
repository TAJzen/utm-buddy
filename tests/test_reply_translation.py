import unittest
from unittest.mock import patch

from src.reply_translation import LocalReplyTranslator, translate_answer


class TestReplyTranslation(unittest.TestCase):
    def setUp(self):
        self.translator = LocalReplyTranslator("missing-local-model")
        self.source = "Take BUS-01 for 6 minutes."

    def test_english_bypasses_the_model(self):
        with patch.object(self.translator, "_translate") as engine:
            self.assertEqual(self.translator.translate(self.source, "en").status, "original")
            engine.assert_not_called()

    def test_model_failure_keeps_original_language_and_text(self):
        with patch.object(self.translator, "_translate", side_effect=RuntimeError):
            reply = self.translator.translate(self.source, "ms")
        self.assertEqual((reply.text, reply.language, reply.status),
                         (self.source, "en", "translation_unavailable"))

    def test_checks_bus_code_and_time(self):
        for output in ("Naik BUS-02 selama 6 minit.", "Naik BUS-01 selama 9 minit."):
            with self.subTest(output=output), patch.object(
                self.translator, "_translate", return_value=output
            ):
                self.assertEqual(self.translator.translate(self.source, "ms").status,
                                 "translation_rejected")

    def test_preserves_requested_campus_name(self):
        with patch.object(self.translator, "_translate", return_value="Semak bas kampus."):
            reply = self.translator.translate("Check with UTM Fleet.", "ms",
                                              protected_terms=("UTM Fleet",))
        self.assertEqual(reply.status, "translation_rejected")

    def test_translation_can_pass_surface_checks(self):
        with patch.object(self.translator, "_translate", return_value="Naik BUS-01 selama 6 minit."):
            reply = self.translator.translate(self.source, "ms")
        self.assertEqual((reply.language, reply.status), ("ms", "translated"))

    def test_service_keeps_sources_and_route_metadata(self):
        response = {
            "answer": self.source,
            "sources": [{"url": "https://example.org"}],
            "route": {"service": "BUS-01", "minutes": 6},
            "gap_task_id": None,
            "status": "answered",
        }
        with patch.object(self.translator, "_translate", return_value="Naik BUS-01 selama 6 minit."):
            result = translate_answer(response, "ms", self.translator)
        for field in ("sources", "route", "gap_task_id", "status"):
            self.assertEqual(result[field], response[field])
        self.assertEqual(result["original_answer"], self.source)
        self.assertEqual(result["reply_language"], "ms")
