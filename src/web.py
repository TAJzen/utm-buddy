"""UTM Buddy on screen. Run: python3 -B -m src.web  then open http://127.0.0.1:8765

Listens on this computer only. Profiles are demo identities with no login.
"""

import argparse
import base64
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from src import campus, forum, words
from src.replies import say
from src.routing import _DATA, bus_stop
from src.service import answer_follow_up, answer_question, shortcut_question
from src.store import DEFAULT_DB, RuleError, Store
from src.understanding import SUPPORTED_LANGUAGES

ROOT = Path(__file__).resolve().parents[1]
FILES = {
    "/": ("web/index.html", "text/html"),
    "/app.js": ("web/app.js", "text/javascript"),
    "/style.css": ("web/style.css", "text/css"),
    "/api/progress": ("data/progress.json", "application/json"),
}
MAX_BODY = 20_000
MAX_UPLOAD = 4_000_000  # about a 3 MB file


def ask(store, data):
    language = data.get("language", "auto")
    if language not in SUPPORTED_LANGUAGES | {"auto"}:
        raise RuleError("Unknown language.")
    options = dict(demo_answers=data.get("demo") is True, store=store)
    typed = data.get("question")
    text, previous = words.in_full(store, typed), words.in_full(store, data.get("previous"))
    if isinstance(previous, str) and 0 < len(previous) <= 500 and isinstance(text, str) and 0 < len(text) <= 500:
        reply = answer_follow_up(previous, text, language, **options)
    else:
        reply = answer_question(text, language, **options)
    unknown = words.question_about(typed, reply)
    # Send the warning label separately so the screen can show it once, in colour.
    key = {"synthetic_demo": "demo_label", "community_approved": "community_label"}.get(reply["knowledge_status"])
    if not key and reply["answer"].startswith(say("suggestion_label", reply["reply_language"])):
        key = "suggestion_label"
    label = say(key or "doc_label", reply["reply_language"])
    if not reply["answer"].startswith(label):
        label = ""
    return dict(reply, label=label.rstrip(": ："), answer=reply["answer"].removeprefix(label),
                ask=shortcut_question(text, reply, store),
                ask_word=unknown and {"term": unknown, "question": say("ask_word", reply["reply_language"]).format(word=unknown)},
                suggestion=key == "suggestion_label",
                can_ask=reply["status"] == "answered" and not reply["route"] and bool(reply["sources"]) and not campus.is_sensitive(text))


def upload(store, data):
    return {"id": store.upload_document(data["title"], data["filename"], base64.b64decode(data["file"], validate=True))}


ACTIONS = {
    "/api/upload": upload,
    "/api/document": lambda s, d: s.review_document(d["document_id"], d["person"], d["decision"]),
    "/api/ask": ask,
    "/api/tip": lambda s, d: {"id": s.contribute(d["gap_id"], d["person"], d["content"], d.get("evidence"), d.get("consent") is True)},
    "/api/way": lambda s, d: {"id": s.suggest_way(d["person"], d["from_id"], d["to_id"], d["how"], d.get("minutes"), d.get("consent") is True)},
    "/api/forum/ask": lambda s, d: {"id": forum.ask_students(s, d["question"])},
    "/api/forum/reply": lambda s, d: {"id": forum.reply_to(s, d["gap_id"], d["person"], d["content"], d.get("consent") is True)},
    "/api/forum/react": lambda s, d: forum.react(s, d["reply_id"], d["person"], d["decision"]),
    "/api/forum/moderate": lambda s, d: {"id": forum.moderate_reply(s, d["reply_id"], d["person"], d["decision"])},
    "/api/word": lambda s, d: {"id": words.teach(s, d["person"], d["term"], d["meaning"])},
    "/api/word/vote": lambda s, d: words.vote(s, d["word_id"], d["person"], d["decision"]),
    "/api/word/moderate": lambda s, d: words.moderate(s, d["word_id"], d["person"], d["decision"]),
    "/api/vote": lambda s, d: s.vote(d["tip_id"], d["person"], d["decision"]),
    "/api/moderate": lambda s, d: {"id": s.moderate(d["tip_id"], d["person"], d["decision"])},
    "/api/withdraw": lambda s, d: s.withdraw(d["record_id"], d["person"]),
    "/api/reject-question": lambda s, d: s.reject_gap(d["gap_id"], d["person"]),
}


def make_server(port=8765, db=DEFAULT_DB):
    store = Store(db)
    words.prepare(store)

    class Handler(BaseHTTPRequestHandler):
        def _send(self, status, body, kind="application/json"):
            if not isinstance(body, bytes):
                body = json.dumps(body, ensure_ascii=False).encode()
            self.send_response(status)
            self.send_header("Content-Type", f"{kind}; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Security-Policy", "default-src 'self'; img-src 'self' data:; base-uri 'none'; frame-ancestors 'self'")
            self.end_headers()
            self.wfile.write(body)

        def _local(self):
            # Blocks other websites from reaching this server through the browser.
            host = self.headers.get("Host", "")
            if host in {f"127.0.0.1:{self.server.server_port}", f"localhost:{self.server.server_port}"}:
                return True
            self._send(403, {"error": "Local use only."})
            return False

        def do_GET(self):
            if not self._local():
                return
            path = self.path.split("?")[0]
            if path == "/api/overview":
                self._send(200, store.overview())
            elif path == "/api/forum":
                self._send(200, forum.board(store))
            elif path == "/api/words":
                self._send(200, words.board(store))
            elif path == "/api/places":
                self._send(200, sorted(({"id": key, "name": place["name"]} for key, place in _DATA["places"].items()
                                        if bus_stop(key) == key), key=lambda place: place["name"]))
            elif path in FILES:
                name, kind = FILES[path]
                self._send(200, (ROOT / name).read_bytes(), kind)
            else:
                self._send(404, {"error": "Not found."})

        def do_POST(self):
            if not self._local():
                return
            action = ACTIONS.get(self.path)
            try:
                size = int(self.headers.get("Content-Length", ""))
            except ValueError:
                size = -1
            if not action:
                return self._send(404, {"error": "Not found."})
            if self.headers.get("Content-Type", "").split(";")[0] != "application/json" or not 0 < size <= (
                MAX_UPLOAD if self.path == "/api/upload" else MAX_BODY
            ):
                self.close_connection = True
                return self._send(400, {"error": "That is too big, or not in the right format."})
            try:
                data = json.loads(self.rfile.read(size))
                if not isinstance(data, dict):
                    raise ValueError
                result = action(store, data)
            except RuleError as error:
                return self._send(400, {"error": str(error)})
            except (ValueError, KeyError, TypeError, AttributeError):
                return self._send(400, {"error": "Something is missing in that request."})
            self._send(200, result or {"ok": True})

        def log_message(self, *args):
            """Keep student questions and paths out of the terminal log."""

    return ThreadingHTTPServer(("127.0.0.1", port), Handler)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    server = make_server(args.port)
    print(f"UTM Buddy is ready: http://127.0.0.1:{args.port}  (Ctrl+C to stop)", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
