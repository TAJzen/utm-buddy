import unittest
from datetime import datetime
from unittest.mock import patch

from src.replies import say
from src.routing import _DATA, plan_route
from src.service import answer_follow_up, answer_question


def journey(origin, destination, demo=False):
    route = plan_route(origin, destination, demo=demo)
    return route["status"], [leg["service_id"] or "walk" for leg in route["legs"]], route["transfer_count"]


class TestRouting(unittest.TestCase):
    def test_design_examples(self):
        self.assertEqual(journey("A", "D", demo=True), ("ok", ["walk", "BUS-01", "BUS-02"], 1))
        self.assertEqual(plan_route("A", "D", demo=True)["total_cost"], 18)
        self.assertEqual(plan_route("E", "D", demo=True)["status"], "no_route")
        self.assertEqual(plan_route("D", "A", demo=True)["status"], "no_route")

    def test_twelve_journeys_on_the_official_map(self):
        # (from, to, bus changes), read by hand from UTM Fleet's shuttle map. None means no route.
        cases = (
            ("CP", "UTMI", 0), ("KP", "CP", 0), ("KTDI", "N28", 0), ("KDSE", "CP", 0),
            ("K910", "KTC", 0), ("KDOJ", "CLUSTER", 0), ("CP", "V01", 0),
            ("KDSE", "KTDI", 1), ("KTC", "KDSE", 0), ("CP", "FKT", 0), ("KP", "KTR", 1), ("KTHO", "K910", 1),
            ("KDSE", "PSZ", None), ("PSZ", "CP", None),
        )
        for origin, destination, changes in cases:
            with self.subTest(origin=origin, destination=destination):
                status, legs, transfers = journey("PLACE_" + origin, "PLACE_" + destination)
                self.assertEqual(status, "no_route" if changes is None else "ok")
                self.assertEqual(transfers, changes or 0)
                if changes is not None:
                    self.assertEqual(len({x for x in legs if x != "walk"}), changes + 1)

    def test_every_official_link_has_a_source(self):
        for link in _DATA["links"]:
            if link["status"] == "official":
                self.assertTrue(link["source_url"].startswith("https://") and link["checked_at"])
                self.assertIn(link["from_id"], _DATA["places"])
                self.assertIn(link["to_id"], _DATA["places"])

    def test_real_student_question(self):
        result = answer_question("how to got to UTMi from CP? where is CP")
        self.assertEqual((result["status"], result["knowledge_status"]), ("answered", "official"))
        self.assertIn("Take Bus A or Bus C from CP to UTM-i.", result["answer"])
        self.assertIn("Centre Point", result["answer"])
        self.assertEqual(set(result["route"]["legs"][0]), {"from_id", "to_id", "mode", "service_id"})

    def at(self, when, question):
        now = datetime.fromisoformat(when + "+08:00")
        with patch("src.service.malaysia_now", return_value=now):
            return answer_question(question)["answer"]

    def test_next_buses_follow_the_clock(self):
        # Checked by hand against UTM Fleet's Bus A1 and C1 to C3 pictures.
        self.assertIn("leave CP at 08:05, 08:15, 08:25.", self.at("2026-12-28T08:00", "CP to UTMi"))
        self.assertIn("leave CP at 23:00.", self.at("2026-12-28T22:30", "CP to UTMi"))
        self.assertIn("No more buses today. On weekdays, the first one leaves CP at 07:15.",
                      self.at("2026-12-28T23:30", "CP to UTMi"))
        # Friday prayers: nothing from 12:40 until 14:00.
        self.assertIn("leave CP at 14:05, 14:20, 14:35.", self.at("2027-01-01T12:41", "CP to UTMi"))
        self.assertIn("leave CP at 12:45, 13:00, 13:15.", self.at("2026-12-28T12:41", "CP to UTMi"))

    def test_weekend_uses_only_the_weekend_bus(self):
        saturday = "2027-01-02T09:10"
        self.assertIn("leave Kolej Dato' Onn Jaafar (KDOJ) at 10:00, 11:00, 12:00.", self.at(saturday, "KDSE to K9"))
        self.assertTrue(self.at(saturday, "KP to CP").startswith("This trip has no bus today. On weekdays:"))
        self.assertIn("No more buses today.", self.at(saturday, "when is the next bus C?"))
        self.assertIn("leave KTR", self.at("2026-12-28T08:00", "when is the next bus F?").replace("Kolej Tun Razak (KTR)", "KTR"))

    def test_place_off_the_bus_map_gets_a_maps_link(self):
        result = answer_question("KDSE to PSZ")
        self.assertEqual(result["answer"], say("use_maps", "en"))
        self.assertTrue(result["sources"][0]["url"].startswith("https://www.google.com/maps/dir/"))
        self.assertIsNone(result["knowledge_status"])

    def test_follow_up_place_completes_the_route(self):
        result = answer_follow_up("Nak pergi UTMi", "CP")
        self.assertEqual((result["status"], result["reply_language"]), ("answered", "ms"))
        self.assertEqual(result["route"]["legs"][0]["from_id"], "PLACE_CP")
        other = answer_follow_up("Take me to FC", "When does PSZ open?")
        self.assertEqual(other["knowledge_status"], "official")
        self.assertIsNone(other["route"])


if __name__ == "__main__":
    unittest.main()
