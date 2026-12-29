"""Student forum: when the chat has no answer, other students can help.

A reply becomes a suggestion in the chat once enough students agree with it.
Suggestions are always labelled, because UTM has not checked them. A moderator
can approve a reply (it becomes a community answer) or hide it.
"""

import re
import sqlite3

from src import campus
from src.slang import tidy
from src.store import CONFIRMATIONS_NEEDED, RuleError, _new_id, _now, _similar, redact
from src.understanding import _EN_WORDS, _ID_WORDS, _MS_ID_WORDS, _MS_WORDS, understand

SUGGEST_AFTER = 1 + CONFIRMATIONS_NEEDED  # The student who wrote it, and two who agree.
_FILLER = (_EN_WORDS | _MS_ID_WORDS | {"utm", "campus", "kampus", "boleh", "bisa", "nak", "mau", "kat", "best", "good", "any", "some"}) - {
    "food", "makan", "makanan", "meal", "meals", "sarapan", "walk", "open", "close", "buku", "parkir", "kopi", "harga"}
_KINDS = {
    "when": re.compile(r"\b(?:when|what time|hours?|open|close|bila|kapan|pukul|jam)\b|什么时候|几点"),
    "cost": re.compile(r"\b(?:how much|cost|price|fee|harga|bayaran|biaya)\b|多少钱|价格"),
    "where": re.compile(r"\b(?:where|which (?:place|shop|building)|di ?mana|kat mana)\b|哪里|在哪"),
    "who": re.compile(r"\b(?:who|siapa)\b|谁"),
}


def _content(text):
    words = re.findall(r"[a-z0-9_]+|[\u4e00-\u9fff]", text.casefold())
    return {re.sub(r"(?<=[a-z]{4})(?:ing|s)$", "", word) for word in words if word not in _FILLER}


def _kind(text):
    return next((kind for kind, rule in _KINDS.items() if rule.search(text.casefold())), None)


def _same_question(gap, understood, text):
    """Same place or trip, the same kind of question, and mostly the same important words."""
    if any(gap[key] != understood[key] for key in ("place_id", "origin_id", "destination_id")):
        return False
    if gap["origin_id"] and gap["destination_id"]:
        return True
    kinds = {_kind(gap["question"]), _kind(text)} - {None}
    a, b = _content(gap["normalised_text"]), _content(understood["normalised_text"])
    return len(kinds) < 2 and bool(a and b) and len(a & b) / len(a | b) >= 0.6


def _open_gap(store, db, gap_id):
    gap = store._one(db, "SELECT * FROM gaps WHERE gap_task_id=?", (gap_id,), "Question not found.")
    if gap["status"] not in ("New", "Under review"):
        raise RuleError("This question is already closed.")
    if campus.is_sensitive(gap["question"]):
        raise RuleError("This question needs trained staff, so students can't answer it here.")
    return gap


_COUNTED = ("SELECT p.*, (SELECT COUNT(*) FROM reactions r WHERE r.reply_id=p.reply_id AND decision='agree') AS agrees, "
            "(SELECT COUNT(*) FROM reactions r WHERE r.reply_id=p.reply_id AND decision='disagree') AS disagrees FROM replies p ")


def _strong(reply):
    """A disagreement counts double, so a disputed reply needs more support."""
    return 1 + reply["agrees"] - 2 * reply["disagrees"] >= SUGGEST_AFTER


def ask_students(store, text):
    """Post a question for other students. The same question is not posted twice."""
    text = str(text).strip()
    if not 5 <= len(text) <= 300:
        raise RuleError("Write a question of 5 to 300 characters.")
    # Other students see the question in full words, without swearing.
    text = tidy(text) or text
    if campus.is_sensitive(text):
        raise RuleError("This needs trained staff, not other students. Ask it in the chat to see who can help.")
    return store.save_gap(text, understand(text))


def reply_to(store, gap_id, person, content, consent=False):
    """Save a student's answer. If it says the same as an earlier one, it counts as agreeing with that one."""
    content = redact(str(content).strip())
    if not consent:
        raise RuleError("Please agree to share this answer.")
    if not 3 <= len(content) <= 500:
        raise RuleError("Write an answer of 3 to 500 characters.")
    with store._db() as db:
        db.execute("BEGIN IMMEDIATE")
        store._require(db, person, "contributor")
        _open_gap(store, db, gap_id)
        others = db.execute("SELECT * FROM replies WHERE gap_task_id=?", (gap_id,)).fetchall()
        if any(row["contributor_id"] == person for row in others):
            raise RuleError("You already answered this question.")
        same = next((row for row in others if row["status"] == "visible" and _similar(row["content"], content)), None)
        if same:
            db.execute("INSERT OR REPLACE INTO reactions VALUES (?,?,?,?)", (same["reply_id"], person, "agree", _now()))
            return same["reply_id"]
        reply = _new_id("REPLY")
        db.execute("INSERT INTO replies (reply_id,gap_task_id,contributor_id,content,created_at) VALUES (?,?,?,?,?)",
                   (reply, gap_id, person, content, _now()))
        return reply


def react(store, reply_id, person, decision):
    """Agree or disagree. Students can change their mind."""
    if decision not in ("agree", "disagree"):
        raise RuleError("Choose agree or disagree.")
    with store._db() as db:
        store._require(db, person, "contributor")
        reply = store._one(db, "SELECT * FROM replies WHERE reply_id=?", (reply_id,), "Answer not found.")
        if reply["contributor_id"] == person:
            raise RuleError("You can't rate your own answer.")
        if reply["status"] != "visible":
            raise RuleError("This answer is closed.")
        db.execute("INSERT OR REPLACE INTO reactions VALUES (?,?,?,?)", (reply_id, person, decision, _now()))


def moderate_reply(store, reply_id, moderator, decision):
    """Approve a reply as a community answer, or hide it. Returns the new record ID when approved."""
    if decision not in ("approve", "hide"):
        raise RuleError("Choose approve or hide.")
    with store._db() as db:
        db.execute("BEGIN IMMEDIATE")
        store._require(db, moderator, "moderator")
        reply = store._one(db, _COUNTED + "WHERE p.reply_id=?", (reply_id,), "Answer not found.")
        if reply["status"] != "visible":
            raise RuleError("This answer is already closed.")
        if decision == "hide":
            db.execute("UPDATE replies SET status='hidden' WHERE reply_id=?", (reply_id,))
            return None
        if not _strong(reply):
            raise RuleError(f"This answer needs {SUGGEST_AFTER} students who agree first.")
        gap = _open_gap(store, db, reply["gap_task_id"])
        record = _new_id("COM")
        db.execute("INSERT INTO records VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                   (record, None, gap["gap_task_id"], gap["intent"], f"Student answer: {gap['question'][:80]}",
                    reply["content"], None, _now()[:10], "community_approved", gap["language"] or "en", gap["place_id"]))
        db.execute("UPDATE replies SET status='approved', record_id=? WHERE reply_id=?", (record, reply_id))
        db.execute("UPDATE gaps SET status='Resolved', review_action='approved' WHERE gap_task_id=?", (gap["gap_task_id"],))
        store._version(db, record, moderator, "approve")
        return record


def _questions(db):
    """Open questions students may see, newest first."""
    rows = db.execute("SELECT * FROM gaps WHERE status IN ('New','Under review') AND reason='missing' "
                      "ORDER BY created_at DESC, rowid DESC LIMIT 200").fetchall()
    return [row for row in rows if not campus.is_sensitive(row["question"])]


def board(store):
    """Everything the forum and review pages show. It never says who asked."""
    with store._db() as db:
        replies = [dict(row, suggested=_strong(row)) for row in db.execute(_COUNTED + "WHERE status<>'hidden' ORDER BY agrees DESC, created_at, p.rowid")]
        votes = db.execute("SELECT * FROM reactions").fetchall()
        for reply in replies:
            reply["votes"] = {row["contributor_id"]: row["decision"] for row in votes if row["reply_id"] == reply["reply_id"]}
        return {
            "needed": SUGGEST_AFTER,
            "profiles": [row[0] for row in db.execute("SELECT contributor_id FROM profiles WHERE role='contributor' ORDER BY 1")],
            "questions": [{**{key: gap[key] for key in ("gap_task_id", "question", "times_asked", "created_at")},
                           "replies": [r for r in replies if r["gap_task_id"] == gap["gap_task_id"] and r["status"] == "visible"]}
                          for gap in _questions(db)],
            "approved": [dict(r, question=db.execute("SELECT question FROM gaps WHERE gap_task_id=?", (r["gap_task_id"],)).fetchone()[0])
                         for r in replies if r["status"] == "approved"],
        }


def find_suggestion(store, understood, text):
    """The best student reply to this question: {"content", "supporters", "strong", "date"}, or None."""
    if campus.is_sensitive(text):
        return None
    try:
        with store._db() as db:
            gaps = [gap["gap_task_id"] for gap in _questions(db) if _same_question(gap, understood, text)]
            found = [row for gap in gaps for row in db.execute(_COUNTED + "WHERE p.gap_task_id=? AND status='visible'", (gap,))]
    except sqlite3.Error:
        return None  # The chat must still answer when storage is busy.
    if not found:
        return None
    best = max(found, key=lambda row: (row["agrees"] - 2 * row["disagrees"], row["created_at"]))
    return {"content": best["content"], "supporters": 1 + best["agrees"], "strong": _strong(best), "date": best["created_at"][:10]}
