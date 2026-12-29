import unittest
from datetime import datetime
from unittest.mock import patch

from src.replies import say
from src.routing import _DATA, bus_stop, plan_route
from src.service import answer_follow_up, answer_question
from src.trips import find_trip


def journey(origin, destination, demo=False):
    route = plan_route(origin, destination, demo=demo)
    return route["status"], [leg["service_id"] or "walk" for leg in route["legs"]], route["transfer_count"]


class TestRouting(unittest.TestCase):
    def setUp(self):
        # Route answers follow the clock, so tests use a fixed Monday morning.
        clock = patch("src.service.malaysia_now", return_value=datetime.fromisoformat("2026-12-28T08:00+08:00"))
        clock.start()
        self.addCleanup(clock.stop)

    def test_design_examples(self):
        self.assertEqual(journey("A", "D", demo=True), ("ok", ["walk", "BUS-01", "BUS-02"], 1))
        self.assertEqual(plan_route("A", "D", demo=True)["total_cost"], 18)
        self.assertEqual(plan_route("E", "D", demo=True)["status"], "no_route")
        self.assertEqual(plan_route("D", "A", demo=True)["status"], "no_route")

    def test_twelve_journeys_by_bus_and_on_foot(self):
        # (from, to, steps, bus changes), checked by hand against the timetable and walking map.
        cases = (
            ("KDSE", "PSZ", ["Bus E", "walk"], 0), ("PSZ", "KDSE", ["walk", "Bus E"], 0),
            ("CP", "PSZ", ["walk"], 0), ("CP", "UTMI", ["Bus A"], 0), ("K910", "CP", ["Bus C"], 0),
            ("KDSE", "N28A", ["Bus E", "walk"], 0), ("KTC", "KDSE", ["Bus E"], 0), ("CP", "V01", ["Bus H"], 0),
            ("KDOJ", "CLUSTER", ["Bus E"], 0), ("V01", "KDSE", ["Bus H", "Bus E"], 1),
            ("KDOJ", "V01", ["Bus E", "Bus H"], 1), ("CLUSTER", "KTR", ["Bus E", "Bus F"], 1),
            ("DEMO_LIBRARY", "PSZ", None, 0), ("FC", "CP", ["walk"], 0),
        )
        for origin, destination, steps, changes in cases:
            with self.subTest(origin=origin, destination=destination):
                start = origin if origin.startswith("DEMO") else bus_stop("PLACE_" + origin)
                status, legs, transfers = journey(start, "PLACE_" + destination)
                self.assertEqual((status, transfers), ("no_route" if steps is None else "ok", changes))
                short = [leg if leg == "walk" else leg[:5] for leg in legs]
                self.assertEqual([x for i, x in enumerate(short) if i == 0 or x != short[i - 1]], steps or [])

    def test_bus_then_walk_to_the_library(self):
        answer = self.at("2026-12-28T10:00", "kdse to library").splitlines()
        self.assertEqual(answer[0], "It's 10:00 now. Be at the KDSE stop by 10:04.")
        self.assertIn("It leaves KDOJ at 10:00 and should reach you around 10:05.", answer[2])
        self.assertIn("Get off at CP.", answer[3])
        self.assertEqual(answer[4], "4. Walk to PSZ library, about 5 min.")
        self.assertEqual(self.at("2026-12-28T10:00", "cp to library"),
                         "Walk to PSZ library, about 5 min.\nPSZ library will be open when you arrive, until 22:00.")

    def test_measured_walks_are_sensible(self):
        for a, b, minutes, *_ in _DATA["walks"]:
            self.assertIn(a, _DATA["places"])
            self.assertIn(b, _DATA["places"])
            self.assertTrue(1 <= minutes <= 31)

    def test_every_official_link_has_a_source(self):
        for link in _DATA["links"]:
            if link["status"] == "official":
                self.assertTrue(link["source_url"].startswith("https://") and link["checked_at"])
                self.assertIn(link["from_id"], _DATA["places"])
                self.assertIn(link["to_id"], _DATA["places"])

    def test_real_student_question(self):
        result = answer_question("how to got to UTMi from CP? where is CP")
        self.assertEqual((result["status"], result["knowledge_status"]), ("answered", "official"))
        self.assertIn("UTM-i", result["answer"])
        self.assertIn("Centre Point", result["answer"])
        self.assertEqual(set(result["route"]["legs"][0]), {"from_id", "to_id", "mode", "service_id"})

    def at(self, when, question):
        now = datetime.fromisoformat(when + "+08:00")
        with patch("src.service.malaysia_now", return_value=now):
            return answer_question(question)["answer"]

    def test_next_buses_follow_the_clock(self):
        # Checked by hand against UTM Fleet's Bus A1 and C1 to C3 pictures.
        self.assertIn("Take Bus A or Bus C. It leaves from this stop at 08:05.",
                      self.at("2026-12-28T08:00", "CP to UTMi"))
        self.assertIn("No more buses make this trip today.", self.at("2026-12-28T23:30", "KDSE to N28"))
        # Friday prayers: nothing from 12:40 until 14:00.
        self.assertIn("around 14:0", self.at("2027-01-01T12:41", "KDSE to CP"))
        self.assertIn("around 12:50", self.at("2026-12-28T12:41", "KDSE to CP"))

    def test_kdse_to_n28_as_a_student_would_explain_it(self):
        # A student described both ways: Bus E to N24 then uphill, or Bus G from KTR to N01.
        morning = self.at("2026-12-28T08:02", "kdse to n28")
        for part in ("Be at the KDSE stop by 08:04", "across the road", "leaves KDOJ at 08:00", "Get off at N24",
                     "Walk uphill to N28", "10:05–11:05 and 15:20–16:20", "Another way: Walk to the KTR"):
            self.assertIn(part, morning)
        afternoon = self.at("2026-12-28T14:20", "kdse to n28")
        for part in ("Bus G. It leaves KTR (K01) at 14:30", "Get off at FKT (N01)", "Another way: Take Bus E1/E3/E5"):
            self.assertIn(part, afternoon)
        # When both are close, the downhill walk to Bus G beats the uphill walk from N24.
        self.assertIn("easy downhill walk", self.at("2026-12-28T07:15", "kdse to n28"))
        in_the_break = self.at("2026-12-28T15:20", "kdse to n28")
        self.assertIn("so walking is quicker", in_the_break)
        self.assertIn("If you would rather take the bus: Take Bus E", in_the_break)

    def test_trips_never_run_backwards(self):
        places = ["PLACE_" + p for p in "KDSE KDOJ KTR K910 CP N28 FKT PSZ V01".split()]
        for weekday in (0, 4, 5):
            for start in range(6 * 60, 24 * 60, 241):
                for a in places:
                    for b in places:
                        trip = find_trip(a, b, start, weekday) if a != b else None
                        now, here = start, a
                        for step in trip or ():
                            self.assertEqual(step["from"], here)
                            self.assertGreaterEqual(step.get("board", now), now)
                            self.assertGreaterEqual(step["arrive"], step.get("board", now))
                            now, here = step["arrive"], step["to"]
                        if trip:
                            self.assertEqual(here, b)

    def test_weekend_uses_only_the_weekend_bus(self):
        saturday = "2027-01-02T09:10"
        self.assertIn("It leaves KDOJ at 10:00", self.at(saturday, "KDSE to K9"))
        self.assertTrue(self.at(saturday, "CP to V01").startswith("No more buses make this trip today."))
        self.assertIn("No more buses today.", self.at(saturday, "when is the next bus C?"))
        self.assertIn("leave KTR", self.at("2026-12-28T08:00", "when is the next bus F?").replace("Kolej Tun Razak (KTR)", "KTR"))

    def test_same_building_gets_a_maps_link(self):
        result = answer_question("Faculty of Computing to N28A")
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
