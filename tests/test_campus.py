import json
import re
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

from src import campus
from src.replies import say
from src.service import answer_question

LANGUAGES = ("en", "ms", "zh", "id")
MONDAY = "2026-12-28T10:00"


class TestCampus(unittest.TestCase):
    def ask(self, question, when=MONDAY, **options):
        with patch("src.service.malaysia_now", return_value=datetime.fromisoformat(when + "+08:00")):
            return answer_question(question, **options)

    def check(self, cases, when=MONDAY):
        for question, wanted in cases.items():
            with self.subTest(question=question):
                reply = self.ask(question, when)
                self.assertEqual((reply["status"], reply["knowledge_status"]), ("answered", "official"))
                self.assertIn(wanted, reply["answer"])
                self.assertTrue(reply["sources"])

    def test_every_saved_fact_is_complete(self):
        for topic in campus._DATA["help"] + campus._LIFE["topics"]:
            with self.subTest(topic=topic["id"]):
                if topic["text"]:
                    self.assertEqual(set(topic["text"]), set(LANGUAGES))
                    # The same amounts, limits and dates must appear in every language.
                    numbers = [sorted(set(re.findall(r"\d[\d.,]*\d|\d", text))) for text in topic["text"].values()]
                    if topic["id"] not in ("PSMCREDIT", "INTERNSHIP", "MAXSTUDY", "GRADUATE", "TRANSFER"):  # Chinese also writes year numbers.
                        self.assertTrue(all(n == numbers[0] for n in numbers), numbers)
                self.assertTrue(set(topic["offices"]) <= set(campus.OFFICES))
                self.assertTrue(topic["offices"] or topic.get("sources"))
                self.assertTrue(set(topic.get("sources", [])) <= set(campus._LIFE["sources"]))
        for source in [*campus._LIFE["sources"].values(), *map(campus.source, campus.OFFICES)]:
            self.assertRegex(source["url"], r"^https://")
            self.assertRegex(source["checked_at"], r"^\d{4}-\d\d-\d\d$")

    def test_student_life_questions(self):
        self.check({
            "how to choose professor for fyp": "Talk to a few lecturers",
            "how many credits for internship": "12 credits",
            "how many credits can i take per semester": "12 to 18",
            "how many credits to graduate": "2.00",
            "what is the minimum cgpa": "1.70",
            "how to get dean's list": "3.67",
            "how do i drop a subject": "week 8",
            "i failed a course what happens": "UK",
            "can i repeat a B- course": "RM75",
            "i'm sick on exam day": "24 hours",
            "how to appeal my grade": "RM50",
            "can i skip class": "80%",
            "visa renewal": "90 days",
            "can i bring a kettle to my hostel": "RM10",
            "macam mana nak pilih penyelia PSM": "Berbincang",
            "怎么退课": "第 8 周",
            "cara pindah jurusan": "2 minggu",
        })

    def test_study_rules_are_not_used_for_postgraduates(self):
        answer = self.ask("how many credits for phd")["answer"]
        self.assertNotIn("12 to 18", answer)
        self.assertIn("bachelor", answer)

    def test_right_office_for_a_problem(self):
        self.check({
            "someone stole my laptop": "07-533 3013",
            "i can't log in to my student portal": "utmidreset",
            "fire at KDSE!": "999",
            "I'm so homesick": "counsellors",
            "what is the emergency number": "999",
            "can i change my hostel room": "college office",
        })

    def test_office_hours_follow_the_clock(self):
        self.assertIn("open now, until 17:00", self.ask("is the faculty office open now")["answer"])
        self.assertIn("tomorrow", self.ask("is the faculty office open now", "2026-12-28T18:00")["answer"])
        # Friday evening: the next opening is Monday.
        self.assertIn("Monday", self.ask("is the faculty office open now", "2027-01-08T18:00")["answer"])
        self.assertIn("public holiday", self.ask("is the faculty office open now", "2027-02-08T10:00")["answer"])
        # Hours that UTM does not publish are never guessed.
        for key, office in campus.OFFICES.items():
            if not office["hours"]:
                now = datetime.fromisoformat(MONDAY)
                self.assertEqual(campus.status_line(key, now, "en"),
                                 say("office_unsure", "en").format(office=office["name"], contact=office["contact"]))

    def test_trip_says_if_the_office_will_be_open(self):
        self.assertIn("closed", self.ask("KDSE to faculty office", "2026-12-28T19:00")["answer"])
        reply = self.ask("How do I go to UTMXCITE from KDSE")
        self.assertIn("Student Union Building", reply["answer"])

    def test_no_buses_on_holidays_and_semester_breaks(self):
        for when in ("2027-02-08T10:00", "2027-02-24T10:00"):
            with self.subTest(when=when):
                self.assertIn(campus.no_bus_reason(datetime.fromisoformat(when).date(), "en"),
                              self.ask("when is the next bus C", when)["answer"])

    def test_dates_and_events(self):
        self.assertIn("31 Jan", self.ask("when is the final exam")["answer"])
        self.assertTrue(self.ask("is today a public holiday", "2027-02-08T10:00")["answer"].startswith("Yes"))
        self.assertTrue(self.ask("is today a public holiday")["answer"].startswith("No"))
        self.assertIn("UTMXCITE", self.ask("what events are coming up")["answer"])
        # Old events drop out by themselves.
        self.assertEqual(self.ask("what events are coming up", "2028-01-10T10:00")["answer"], say("events_none", "en"))

    def test_lecturers(self):
        self.check({
            "who is the dean of faculty of computing": "fc-dean@utm.my",
            "siapa dekan fakulti komputeran": "fc-dean@utm.my",
            "who can supervise nlp fyp": "@utm.my",
            "who is dr shahizan": "Works on:",
        })
        self.assertNotIn("fc-dean", self.ask("who is the dean of mechanical faculty")["answer"])
        self.assertNotIn("Fauzi", self.ask("Dr Ismail college food")["answer"])
        self.assertEqual(self.ask("who is prof zzyzx")["answer"].split("\n")[0], say("people_unknown", "en").split("\n")[0])
        people = json.loads((Path(__file__).resolve().parents[1] / "data" / "people.json").read_text(encoding="utf-8"))
        self.assertNotIn("linkedin", json.dumps(people).casefold())


if __name__ == "__main__":
    unittest.main()
