"""SQLite storage for unanswered questions, student tips and moderation.

Profiles are demo identities, not a login. Do not expose this to the internet
until real sign-in protects the moderator role.
"""

import json
import re
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

from src.documents import DocumentError, best_passage, read_text
from src.routing import _DATA, bus_stop, place_name
from src.trips import LAST_WALK, walk_minutes

DEFAULT_DB = Path(__file__).resolve().parents[1] / "var" / "utm_buddy.db"
CONFIRMATIONS_NEEDED = 2
SCHEMA = """
CREATE TABLE IF NOT EXISTS profiles (
  contributor_id TEXT PRIMARY KEY, role TEXT NOT NULL CHECK (role IN ('contributor','moderator')),
  declared_areas TEXT NOT NULL DEFAULT '[]', created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS gaps (
  gap_task_id TEXT PRIMARY KEY, question TEXT NOT NULL, normalised_text TEXT NOT NULL, language TEXT,
  intent TEXT NOT NULL, place_id TEXT, origin_id TEXT, destination_id TEXT, reason TEXT NOT NULL,
  created_at TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'New'
    CHECK (status IN ('New','Under review','Resolved','Rejected','Duplicate')),
  review_action TEXT, duplicate_of TEXT REFERENCES gaps, times_asked INTEGER NOT NULL DEFAULT 1);
CREATE TABLE IF NOT EXISTS contributions (
  contribution_id TEXT PRIMARY KEY, contributor_id TEXT NOT NULL REFERENCES profiles,
  gap_task_id TEXT NOT NULL REFERENCES gaps, kind TEXT NOT NULL CHECK (kind IN ('food','route')),
  place_id TEXT, content TEXT NOT NULL, evidence TEXT, consent_ref TEXT NOT NULL, created_at TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'pending'
    CHECK (status IN ('pending','community_approved','disputed','rejected','withdrawn')));
CREATE TABLE IF NOT EXISTS shortcuts (
  contribution_id TEXT PRIMARY KEY REFERENCES contributions, from_id TEXT NOT NULL, to_id TEXT NOT NULL,
  minutes INTEGER CHECK (minutes BETWEEN 1 AND 30));
CREATE TABLE IF NOT EXISTS confirmations (
  confirmation_id TEXT PRIMARY KEY, contribution_id TEXT NOT NULL REFERENCES contributions,
  contributor_id TEXT NOT NULL REFERENCES profiles, decision TEXT NOT NULL CHECK (decision IN ('confirm','dispute')),
  created_at TEXT NOT NULL, UNIQUE (contribution_id, contributor_id));
CREATE TABLE IF NOT EXISTS records (
  id TEXT PRIMARY KEY, contribution_id TEXT UNIQUE REFERENCES contributions, gap_task_id TEXT REFERENCES gaps,
  kind TEXT NOT NULL, title TEXT NOT NULL, answer TEXT NOT NULL, source_url TEXT, checked_at TEXT NOT NULL,
  status TEXT NOT NULL, language TEXT NOT NULL, place_id TEXT);
CREATE TABLE IF NOT EXISTS versions (
  version_id TEXT PRIMARY KEY, record_id TEXT NOT NULL REFERENCES records, version_number INTEGER NOT NULL,
  snapshot TEXT NOT NULL, reviewer_id TEXT NOT NULL REFERENCES profiles, review_decision TEXT NOT NULL,
  reviewed_at TEXT NOT NULL, UNIQUE (record_id, version_number));
CREATE TABLE IF NOT EXISTS documents (
  document_id TEXT PRIMARY KEY, title TEXT NOT NULL, filename TEXT NOT NULL, text TEXT NOT NULL,
  uploaded_by TEXT NOT NULL, created_at TEXT NOT NULL, reviewer_id TEXT REFERENCES profiles, reviewed_at TEXT,
  status TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending','approved','rejected','withdrawn')));
CREATE TABLE IF NOT EXISTS replies (
  reply_id TEXT PRIMARY KEY, gap_task_id TEXT NOT NULL REFERENCES gaps, contributor_id TEXT NOT NULL REFERENCES profiles,
  content TEXT NOT NULL, created_at TEXT NOT NULL, record_id TEXT REFERENCES records,
  status TEXT NOT NULL DEFAULT 'visible' CHECK (status IN ('visible','approved','hidden')),
  UNIQUE (gap_task_id, contributor_id));
CREATE TABLE IF NOT EXISTS reactions (
  reply_id TEXT NOT NULL REFERENCES replies, contributor_id TEXT NOT NULL REFERENCES profiles,
  decision TEXT NOT NULL CHECK (decision IN ('agree','disagree')), created_at TEXT NOT NULL,
  PRIMARY KEY (reply_id, contributor_id));
"""
DEMO_PROFILES = (("STUDENT-1", "contributor"), ("STUDENT-2", "contributor"),
                 ("STUDENT-3", "contributor"), ("STUDENT-4", "contributor"),
                 ("STUDENT-5", "contributor"), ("MODERATOR-1", "moderator"))
_PRIVATE = (
    (re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+"), "[email]"),
    (re.compile(r"\b[A-Za-z]{1,2}\d{2}[A-Za-z]{2}\d{4}\b"), "[matric number]"),
    (re.compile(r"\+?\d(?:[\s-]?\d){7,}"), "[number]"),
)


class RuleError(ValueError):
    """The action breaks a review rule. The message is safe to show."""


def redact(text):
    for pattern, label in _PRIVATE:
        text = pattern.sub(label, text)
    return text


def _now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _new_id(prefix):
    return f"{prefix}-{uuid.uuid4().hex[:8].upper()}"


def _similar(first, second):
    a, b = (set(re.findall(r"[a-z0-9_]+|[\u4e00-\u9fff]", t.casefold())) for t in (first, second))
    return bool(a and b) and len(a & b) / len(a | b) >= 0.6


class Store:
    def __init__(self, path=DEFAULT_DB):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._db() as db:
            db.executescript(SCHEMA)
            db.executemany("INSERT OR IGNORE INTO profiles (contributor_id, role, created_at) VALUES (?,?,?)",
                           [(name, role, _now()) for name, role in DEMO_PROFILES])

    @contextmanager
    def _db(self):
        db = sqlite3.connect(self.path, timeout=5)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys = ON")
        try:
            with db:
                yield db
        finally:
            db.close()

    @staticmethod
    def _one(db, sql, values, missing):
        row = db.execute(sql, values).fetchone()
        if row is None:
            raise RuleError(missing)
        return row

    def _require(self, db, person, role):
        profile = self._one(db, "SELECT * FROM profiles WHERE contributor_id=?", (person,), "Unknown profile.")
        if profile["role"] != role:
            raise RuleError(f"Only a {role} can do this.")

    # Unanswered questions
    def try_save_gap(self, text, understood):
        try:
            return self.save_gap(text, understood)
        except sqlite3.Error:
            return None

    def save_gap(self, text, understood):
        question, normalised = redact(text.strip()), redact(understood["normalised_text"])
        keys = [understood[k] for k in ("intent", "place_id", "origin_id", "destination_id")]
        with self._db() as db:
            db.execute("BEGIN IMMEDIATE")
            for row in db.execute(
                "SELECT * FROM gaps WHERE intent=? AND place_id IS ? AND origin_id IS ? AND destination_id IS ? "
                "AND status IN ('New','Under review')", keys
            ):
                same_route = bool(row["origin_id"] and row["destination_id"])
                if same_route or _similar(row["normalised_text"], normalised):
                    db.execute("UPDATE gaps SET times_asked=times_asked+1 WHERE gap_task_id=?", (row["gap_task_id"],))
                    return row["gap_task_id"]
            task = _new_id("GAP")
            db.execute(
                "INSERT INTO gaps (gap_task_id,question,normalised_text,language,intent,place_id,origin_id,"
                "destination_id,reason,created_at) VALUES (?,?,?,?,?,?,?,?,?,?)",
                (task, question, normalised, understood["detected_language"], *keys, "missing", _now()))
            return task

    def reject_gap(self, gap_id, moderator):
        with self._db() as db:
            self._require(db, moderator, "moderator")
            changed = db.execute("UPDATE gaps SET status='Rejected', review_action='rejected' "
                                 "WHERE gap_task_id=? AND status IN ('New','Under review')", (gap_id,)).rowcount
            if not changed:
                raise RuleError("This question is already closed.")

    # Student tips
    def contribute(self, gap_id, person, content, evidence="", consent=False):
        content, evidence = redact(str(content).strip()), str(evidence or "").strip()
        if not consent:
            raise RuleError("Please agree to share this tip.")
        if not 5 <= len(content) <= 500:
            raise RuleError("Write a tip of 5 to 500 characters.")
        if len(evidence) > 300 or (evidence and not re.fullmatch(r"https?://[^\s<>\"]+", evidence)):
            raise RuleError("The link must start with http:// or https://.")
        with self._db() as db:
            self._require(db, person, "contributor")
            gap = self._one(db, "SELECT * FROM gaps WHERE gap_task_id=?", (gap_id,), "Question not found.")
            if gap["status"] not in ("New", "Under review"):
                raise RuleError("This question is already closed.")
            if gap["intent"] not in ("food", "route"):
                raise RuleError("Students can add food and route tips. Other facts need an official UTM source.")
            tip = _new_id("TIP")
            db.execute("INSERT INTO contributions (contribution_id,contributor_id,gap_task_id,kind,place_id,content,"
                       "evidence,consent_ref,created_at) VALUES (?,?,?,?,?,?,?,?,?)",
                       (tip, person, gap_id, gap["intent"], gap["place_id"], content, evidence or None,
                        f"in-app {_now()}", _now()))
            db.execute("UPDATE gaps SET status='Under review' WHERE gap_task_id=?", (gap_id,))
            return tip

    def suggest_way(self, person, origin, destination, how, minutes=None, consent=False):
        """Save a student's own way between two places. With `minutes` it is a walk the route planner can use."""
        how, origin, destination = redact(str(how).strip()), bus_stop(origin), bus_stop(destination)
        if not consent:
            raise RuleError("Please agree to share this tip.")
        if origin not in _DATA["places"] or destination not in _DATA["places"] or origin == destination:
            raise RuleError("Choose two different places.")
        if not 5 <= len(how) <= 500:
            raise RuleError("Describe the way in 5 to 500 characters.")
        if minutes is not None and (type(minutes) is not int or not 1 <= minutes <= LAST_WALK):
            raise RuleError(f"Walking minutes must be from 1 to {LAST_WALK}.")
        question = f"A quicker way from {place_name(origin)} to {place_name(destination)}"
        with self._db() as db:
            self._require(db, person, "contributor")
            gap, tip = _new_id("GAP"), _new_id("TIP")
            db.execute("INSERT INTO gaps (gap_task_id,question,normalised_text,intent,origin_id,destination_id,"
                       "reason,created_at,status) VALUES (?,?,?,?,?,?,?,?,?)",
                       (gap, question, question, "route", origin, destination, "student_shortcut", _now(), "Under review"))
            db.execute("INSERT INTO contributions (contribution_id,contributor_id,gap_task_id,kind,content,"
                       "consent_ref,created_at) VALUES (?,?,?,?,?,?,?)",
                       (tip, person, gap, "route", how, f"in-app {_now()}", _now()))
            db.execute("INSERT INTO shortcuts VALUES (?,?,?,?)", (tip, origin, destination, minutes))
            return tip

    def shortcuts(self):
        """Approved walks from students, for the route planner."""
        try:
            with self._db() as db:
                return [dict(row) for row in db.execute(
                    "SELECT s.from_id, s.to_id, s.minutes, r.answer AS how, r.checked_at FROM shortcuts s "
                    "JOIN records r USING (contribution_id) "
                    "WHERE r.status='community_approved' AND s.minutes IS NOT NULL")]
        except sqlite3.Error:
            return []

    def vote(self, tip_id, person, decision):
        if decision not in ("confirm", "dispute"):
            raise RuleError("Choose confirm or dispute.")
        with self._db() as db:
            self._require(db, person, "contributor")
            tip = self._one(db, "SELECT * FROM contributions WHERE contribution_id=?", (tip_id,), "Tip not found.")
            if tip["contributor_id"] == person:
                raise RuleError("You can't check your own tip.")
            if tip["status"] != "pending":
                raise RuleError("This tip is no longer waiting for checks.")
            try:
                db.execute("INSERT INTO confirmations VALUES (?,?,?,?,?)",
                           (_new_id("VOTE"), tip_id, person, decision, _now()))
            except sqlite3.IntegrityError:
                raise RuleError("You already checked this tip.") from None
            if decision == "dispute":
                db.execute("UPDATE contributions SET status='disputed' WHERE contribution_id=?", (tip_id,))

    # Moderation
    def _version(self, db, record_id, moderator, decision):
        record = dict(db.execute("SELECT * FROM records WHERE id=?", (record_id,)).fetchone())
        number = db.execute("SELECT COALESCE(MAX(version_number),0)+1 FROM versions WHERE record_id=?",
                            (record_id,)).fetchone()[0]
        db.execute("INSERT INTO versions VALUES (?,?,?,?,?,?,?)",
                   (_new_id("VER"), record_id, number, json.dumps(record), moderator, decision, _now()))

    def moderate(self, tip_id, moderator, decision):
        if decision not in ("approve", "reject"):
            raise RuleError("Choose approve or reject.")
        with self._db() as db:
            db.execute("BEGIN IMMEDIATE")
            self._require(db, moderator, "moderator")
            tip = self._one(db, "SELECT * FROM contributions WHERE contribution_id=?", (tip_id,), "Tip not found.")
            if tip["status"] not in ("pending", "disputed"):
                raise RuleError("This tip is already closed.")
            if decision == "reject":
                db.execute("UPDATE contributions SET status='rejected' WHERE contribution_id=?", (tip_id,))
                return None
            if tip["status"] == "disputed":
                raise RuleError("A student disputed this tip, so it can't be approved.")
            votes = db.execute("SELECT COUNT(*) FROM confirmations WHERE contribution_id=? AND decision='confirm' "
                               "AND contributor_id<>?", (tip_id, tip["contributor_id"])).fetchone()[0]
            if votes < CONFIRMATIONS_NEEDED:
                raise RuleError(f"This tip needs {CONFIRMATIONS_NEEDED} student checks. It has {votes}.")
            gap = db.execute("SELECT * FROM gaps WHERE gap_task_id=?", (tip["gap_task_id"],)).fetchone()
            record = _new_id("COM")
            db.execute("INSERT INTO records VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                       (record, tip_id, gap["gap_task_id"], tip["kind"], f"Student tip: {gap['question'][:80]}",
                        tip["content"], tip["evidence"], _now()[:10], "community_approved",
                        gap["language"] or "en", tip["place_id"]))
            db.execute("UPDATE contributions SET status='community_approved' WHERE contribution_id=?", (tip_id,))
            db.execute("UPDATE gaps SET status='Resolved', review_action='approved' WHERE gap_task_id=?",
                       (gap["gap_task_id"],))
            self._version(db, record, moderator, "approve")
            return record

    def withdraw(self, record_id, moderator):
        """Undo an approval: hide the record, keep its history and reopen the question."""
        with self._db() as db:
            self._require(db, moderator, "moderator")
            record = self._one(db, "SELECT * FROM records WHERE id=?", (record_id,), "Record not found.")
            if record["status"] != "community_approved":
                raise RuleError("This tip is already withdrawn.")
            db.execute("UPDATE records SET status='withdrawn' WHERE id=?", (record_id,))
            db.execute("UPDATE contributions SET status='withdrawn' WHERE contribution_id=?",
                       (record["contribution_id"],))
            db.execute("UPDATE replies SET status='hidden' WHERE record_id=?", (record_id,))
            db.execute("UPDATE gaps SET status='New', review_action='withdrawn' WHERE gap_task_id=?",
                       (record["gap_task_id"],))
            self._version(db, record_id, moderator, "withdraw")

    def find_community(self, understood, text):
        """Find an approved tip for the same journey, or the same question about the same place."""
        try:
            with self._db() as db:
                rows = db.execute(
                    "SELECT r.*, g.normalised_text, g.origin_id, g.destination_id, s.minutes FROM records r "
                    "JOIN gaps g USING (gap_task_id) LEFT JOIN shortcuts s USING (contribution_id) WHERE r.status='community_approved' AND r.kind=? "
                    "ORDER BY r.checked_at DESC, r.rowid DESC", (understood["intent"],)).fetchall()
        except sqlite3.Error:
            return None
        for row in rows:
            if row["kind"] == "route":
                match = row["origin_id"] and (bus_stop(row["origin_id"]), bus_stop(row["destination_id"])) == (
                    bus_stop(understood["origin_id"]), bus_stop(understood["destination_id"]))
            else:
                match = row["place_id"] == understood["place_id"] and _similar(
                    row["normalised_text"], understood["normalised_text"])
            if match:
                return dict(row)
        return None

    # Staff documents
    def upload_document(self, title, filename, data):
        title, filename = str(title).strip(), Path(str(filename)).name
        if not 3 <= len(title) <= 120:
            raise RuleError("Give the document a title of 3 to 120 characters.")
        try:
            text = read_text(filename, data)
        except DocumentError as error:
            raise RuleError(str(error)) from None
        with self._db() as db:
            document = _new_id("DOC")
            db.execute("INSERT INTO documents (document_id,title,filename,text,uploaded_by,created_at) "
                       "VALUES (?,?,?,?,?,?)", (document, title, filename[:200], text, "STAFF-1", _now()))
            return document

    def review_document(self, document_id, moderator, decision):
        allowed = {"approve": ("pending", "approved"), "reject": ("pending", "rejected"),
                   "withdraw": ("approved", "withdrawn")}
        if decision not in allowed:
            raise RuleError("Choose approve, reject or withdraw.")
        before, after = allowed[decision]
        with self._db() as db:
            self._require(db, moderator, "moderator")
            if not db.execute("UPDATE documents SET status=?, reviewer_id=?, reviewed_at=? "
                              "WHERE document_id=? AND status=?",
                              (after, moderator, _now(), document_id, before)).rowcount:
                raise RuleError("This document was already reviewed.")

    def find_document(self, text, strict=False):
        try:
            with self._db() as db:
                rows = db.execute("SELECT title, text, substr(reviewed_at,1,10) AS checked_at FROM documents "
                                  "WHERE status='approved' ORDER BY reviewed_at DESC").fetchall()
        except sqlite3.Error:
            return None
        return best_passage(text, rows, strict)

    def overview(self):
        with self._db() as db:
            def rows(sql):
                return [dict(r) for r in db.execute(sql)]

            tips = rows(
                "SELECT c.*, g.question, r.id AS record_id, s.minutes, s.from_id, s.to_id, "
                "(SELECT COUNT(*) FROM confirmations v WHERE v.contribution_id=c.contribution_id "
                "AND decision='confirm') AS confirms "
                "FROM contributions c JOIN gaps g USING (gap_task_id) LEFT JOIN records r USING (contribution_id) "
                "LEFT JOIN shortcuts s USING (contribution_id) ORDER BY c.created_at DESC, c.rowid DESC LIMIT 200")
            for tip in tips:
                tip["map_minutes"] = walk_minutes(tip["from_id"], tip["to_id"]) if tip["from_id"] else None
            return {
                "documents": rows("SELECT document_id, title, filename, status, substr(text,1,3000) AS preview, "
                                  "length(text) AS length FROM documents ORDER BY created_at DESC, rowid DESC LIMIT 100"),
                "profiles": rows("SELECT contributor_id, role FROM profiles ORDER BY role, contributor_id"),
                "gaps": rows("SELECT * FROM gaps ORDER BY created_at DESC, rowid DESC LIMIT 200"),
                "tips": tips,
            }
