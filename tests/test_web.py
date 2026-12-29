import base64
import http.client
import json
import threading
import unittest
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from src.web import make_server


class TestWeb(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = TemporaryDirectory()
        cls.server = make_server(0, Path(cls.tmp.name) / "web.db")
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.tmp.cleanup()

    def setUp(self):
        # Route answers follow the clock, so tests use a fixed Monday morning.
        clock = patch("src.service.malaysia_now", return_value=datetime.fromisoformat("2026-12-28T08:00+08:00"))
        clock.start()
        self.addCleanup(clock.stop)

    def call(self, method, path, data=None, **headers):
        connection = http.client.HTTPConnection("127.0.0.1", self.server.server_port, timeout=5)
        self.addCleanup(connection.close)
        body = data if isinstance(data, (bytes, type(None))) else json.dumps(data)
        connection.request(method, path, body, {"Content-Type": "application/json", **headers})
        response = connection.getresponse()
        return response.status, response.read().decode()

    def test_pages_load(self):
        for path in ("/", "/app.js", "/style.css", "/api/progress", "/api/overview"):
            with self.subTest(path=path):
                self.assertEqual(self.call("GET", path)[0], 200)
        self.assertEqual(self.call("GET", "/../src/web.py")[0], 404)

    def test_ask_and_follow_up(self):
        status, body = self.call("POST", "/api/ask", {"question": "Take me to N28A"})
        self.assertEqual((status, json.loads(body)["status"]), (200, "clarify"))
        reply = json.loads(self.call("POST", "/api/ask", {"question": "KDSE", "previous": "Take me to N28A"})[1])
        self.assertEqual((reply["knowledge_status"], reply["label"]), ("official", ""))
        self.assertIn("N28A", reply["answer"])
        self.assertEqual(reply["route"]["legs"][0]["from_id"], "PLACE_KDSE")

    def test_student_can_send_a_way_from_the_chat(self):
        reply = json.loads(self.call("POST", "/api/ask", {"question": "KTDI to N28"})[1])
        way = dict(person="STUDENT-1", from_id=reply["ask"]["from_id"], to_id=reply["ask"]["to_id"],
                   how="Use the back stairs", minutes=5, consent=True)
        self.assertEqual(self.call("POST", "/api/way", way)[0], 200)
        self.assertEqual(self.call("POST", "/api/way", dict(way, to_id=["x"]))[0], 400)
        tip = json.loads(self.call("GET", "/api/overview")[1])["tips"][0]
        self.assertEqual((tip["minutes"], tip["map_minutes"], tip["status"]), (5, 8, "pending"))
        self.assertIn("PLACE_KDSE", self.call("GET", "/api/places")[1])

    def test_bad_input_gets_a_clear_reply(self):
        for question in ("", "   ", "x" * 501, None, 5, ["a"]):
            with self.subTest(question=question):
                status, body = self.call("POST", "/api/ask", {"question": question})
                self.assertEqual((status, json.loads(body)["status"]), (200, "clarify"))
        for data in (b"not json", b"[]", {"question": "hi", "language": "xx"}):
            self.assertEqual(self.call("POST", "/api/ask", data)[0], 400)
        self.assertEqual(self.call("POST", "/api/vote", {"tip_id": "x"})[0], 400)

    def test_upload_then_ask(self):
        file = base64.b64encode(b"The badminton court at the sports hall costs RM5 per hour to book.").decode()
        status, body = self.call("POST", "/api/upload", {"title": "Sports hall fees", "filename": "fees.txt", "file": file})
        self.assertEqual(status, 200)
        document = json.loads(body)["id"]
        self.call("POST", "/api/document", {"document_id": document, "person": "MODERATOR-1", "decision": "approve"})
        reply = json.loads(self.call("POST", "/api/ask", {"question": "How much does it cost to book the badminton court?"})[1])
        self.assertIn("RM5 per hour", reply["answer"])
        self.assertEqual(reply["label"], "From a UTM document")
        bad = {"title": "Bad", "filename": "x.txt", "file": "not base64!"}
        self.assertEqual(self.call("POST", "/api/upload", bad)[0], 400)

    def test_other_websites_are_blocked(self):
        self.assertEqual(self.call("GET", "/api/overview", Host="evil.example")[0], 403)
        self.assertEqual(self.call("POST", "/api/ask", b"{}", **{"Content-Type": "text/plain"})[0], 400)


if __name__ == "__main__":
    unittest.main()
