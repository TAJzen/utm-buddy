import io
import unittest
import zipfile
from pathlib import Path
from tempfile import TemporaryDirectory

from src.documents import DocumentError, best_passage, read_text
from src.service import answer_question
from src.store import RuleError, Store

RULES = """Swimming pool
The swimming pool opens from 9:00 to 18:00 on weekdays.
Entry for students costs RM2.
Lockers
Bring your own padlock for the changing room lockers."""


def docx(xml):
    data = io.BytesIO()
    with zipfile.ZipFile(data, "w") as archive:
        archive.writestr("word/document.xml", xml)
    return data.getvalue()


class TestDocuments(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.store = Store(Path(tmp.name) / "docs.db")

    def ask(self, question):
        return answer_question(question, store=self.store)

    def test_only_approved_documents_answer(self):
        question = "What time does the swimming pool open?"
        document = self.store.upload_document("Pool rules", "pool.txt", RULES.encode())
        self.assertNotIn("9:00", self.ask(question)["answer"])
        with self.assertRaises(RuleError):
            self.store.review_document(document, "STUDENT-1", "approve")
        self.store.review_document(document, "MODERATOR-1", "approve")
        reply = self.ask(question)
        self.assertIn("9:00 to 18:00", reply["answer"])
        self.assertEqual((reply["knowledge_status"], reply["sources"][0]["title"]), ("official", "Pool rules"))
        self.store.review_document(document, "MODERATOR-1", "withdraw")
        self.assertNotIn("9:00", self.ask(question)["answer"])

    def test_unrelated_questions_ignore_the_document(self):
        document = self.store.upload_document("Pool rules", "pool.txt", RULES.encode())
        self.store.review_document(document, "MODERATOR-1", "approve")
        for question in ("When does the library open?", "CP to UTMi", "Where is KTDI?", "What is my CGPA?", "hi"):
            with self.subTest(question=question):
                self.assertNotIn("From a UTM document", self.ask(question)["answer"])

    def test_word_file_with_a_table(self):
        w = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
        cell = "<w:tc><w:p><w:r><w:t>{}</w:t></w:r></w:p></w:tc>"
        text = read_text("Hours.DOCX", docx(
            f'<w:document xmlns:w="{w}"><w:body><w:p><w:r><w:t>Pool opening hours</w:t></w:r></w:p>'
            f'<w:tbl><w:tr>{cell.format("Monday")}{cell.format("9:00 to 18:00")}</w:tr></w:tbl></w:body></w:document>'))
        self.assertEqual(text, "Pool opening hours\nMonday | 9:00 to 18:00")
        found = best_passage("pool hours on monday", [{"title": "Pool", "text": text, "checked_at": None}])
        self.assertEqual(found["text"], "Pool opening hours: Monday | 9:00 to 18:00")

    def test_unusable_files_are_refused(self):
        for name, data in (("a.pdf", b"%PDF"), ("a.docx", b"nope"), ("a.txt", b"short"), ("a.txt", b"\xff\xfe" * 30),
                           ("a.txt", b"x " * 200_000), ("a.docx", docx("<!DOCTYPE x><x/>")), ("a.docx", docx("<x/>"))):
            with self.subTest(name=name, data=data[:10]), self.assertRaises(DocumentError):
                read_text(name, data)


if __name__ == "__main__":
    unittest.main()
