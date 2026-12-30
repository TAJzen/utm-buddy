"""New slang, taught by students.

Slang changes faster than any saved list. When the chat gets stuck on a word it
doesn't know, it asks what the word means. Two other students and a moderator
check the meaning before the chat uses it.
"""

import re
import sqlite3

from src import campus
from src.slang import _DROP, _SHORT, common_words, feeling, is_greeting, is_thanks, swears, tidy
from src.spelling import _known
from src.store import CONFIRMATIONS_NEEDED, RuleError, _new_id, _now, redact

SCHEMA = """
CREATE TABLE IF NOT EXISTS words (
  word_id TEXT PRIMARY KEY, term TEXT NOT NULL, meaning TEXT NOT NULL,
  contributor_id TEXT NOT NULL REFERENCES profiles, created_at TEXT NOT NULL,
  reviewer_id TEXT REFERENCES profiles, reviewed_at TEXT,
  status TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending','approved','rejected','withdrawn')));
CREATE UNIQUE INDEX IF NOT EXISTS one_meaning ON words (term) WHERE status='approved';
CREATE TABLE IF NOT EXISTS word_votes (
  word_id TEXT NOT NULL REFERENCES words, contributor_id TEXT NOT NULL REFERENCES profiles,
  decision TEXT NOT NULL CHECK (decision IN ('agree','disagree')), PRIMARY KEY (word_id, contributor_id));
"""
_TERM = re.compile(r"[a-z][a-z0-9]{1,19}|[\u4e00-\u9fff]{2,8}")
_MEANING = re.compile(r"[\w\s'’-]+")
_ENDINGS = re.compile(r"(?:nya|kan|lah|ing|ed|er|ly|es|s|an|i)$")
_STARTS = re.compile(r"^(?:mem|men|meng|ber|ter|per|pe|me|di|ke|se)")


def prepare(store):
    with store._db() as db:
        db.executescript(SCHEMA)


def _plain(word):
    from src.understanding import FIXTURE_PLACE_ALIASES, _EN_WORDS, _ID_WORDS, _MS_ID_WORDS, _MS_WORDS

    return (word in common_words("en") or word in common_words("ms") or word in _known() or word in _DROP
            or word in _EN_WORDS | _MS_WORDS | _ID_WORDS | _MS_ID_WORDS or word in FIXTURE_PLACE_ALIASES
            or any(word in table for table in _SHORT.values()))


def is_known(word):
    """True if the app can already read this word, also with a typo or an ending."""
    word = word.casefold()
    if _plain(word) or tidy(word) != word or is_thanks(word) or is_greeting(word) or feeling(word):
        return True
    stems = {_ENDINGS.sub("", word), _STARTS.sub("", word), _ENDINGS.sub("", _STARTS.sub("", word))}
    return any(len(stem) > 2 and (_plain(stem) or _plain(stem + "e")) for stem in stems - {word})


def unknown_word(text):
    """The one word that may have confused the app, or None. Names, numbers and links are skipped."""
    found = [m[0] for m in re.finditer(r"(?<![\w@#./'’-])[A-Za-z]{3,20}(?![\w@/'’-]|\.\w)", text)]
    found = [w for w in found if w.islower() or text.isupper() or text.startswith(w)]
    unknown = list(dict.fromkeys(w.casefold() for w in found if not is_known(w)))
    # Several strange words mean another language or random typing, not one new slang word.
    return unknown[0] if len(unknown) == 1 else None


def teach(store, person, term, meaning):
    """Save what a new word means. The chat does not use it until it is checked."""
    term, meaning = str(term).strip().casefold(), " ".join(redact(str(meaning)).split())
    if not _TERM.fullmatch(term):
        raise RuleError("Write one word, without spaces or symbols.")
    if not 2 <= len(meaning) <= 40 or not _MEANING.fullmatch(meaning):
        raise RuleError("Write the meaning in a few plain words, up to 40 characters.")
    if swears(term) or swears(meaning):
        raise RuleError("Please leave out swear words.")
    if term.isascii() and is_known(term):
        raise RuleError("The app already knows this word.")
    if term == meaning.casefold():
        raise RuleError("Write what the word means, in other words.")
    with store._db() as db:
        store._require(db, person, "contributor")
        if db.execute("SELECT 1 FROM words WHERE term=? AND status='approved'", (term,)).fetchone():
            raise RuleError("The app already knows this word.")
        same = db.execute("SELECT * FROM words WHERE term=? AND lower(meaning)=lower(?) AND status='pending'",
                          (term, meaning)).fetchone()
        if same:
            # The same meaning from someone else is a check, not a second word.
            if same["contributor_id"] == person:
                raise RuleError("You already sent this word.")
            db.execute("INSERT OR REPLACE INTO word_votes VALUES (?,?,'agree')", (same["word_id"], person))
            return same["word_id"]
        word_id = _new_id("WORD")
        db.execute("INSERT INTO words (word_id,term,meaning,contributor_id,created_at) VALUES (?,?,?,?,?)",
                   (word_id, term, meaning, person, _now()))
        return word_id


def vote(store, word_id, person, decision):
    if decision not in ("agree", "disagree"):
        raise RuleError("Choose agree or disagree.")
    with store._db() as db:
        store._require(db, person, "contributor")
        word = store._one(db, "SELECT * FROM words WHERE word_id=?", (word_id,), "Word not found.")
        if word["contributor_id"] == person:
            raise RuleError("You can't check your own word.")
        if word["status"] != "pending":
            raise RuleError("This word is no longer waiting for checks.")
        db.execute("INSERT OR REPLACE INTO word_votes VALUES (?,?,?)", (word_id, person, decision))


_COUNTED = ("SELECT w.*, (SELECT COUNT(*) FROM word_votes v WHERE v.word_id=w.word_id AND decision='agree') AS agrees, "
            "(SELECT COUNT(*) FROM word_votes v WHERE v.word_id=w.word_id AND decision='disagree') AS disagrees FROM words w ")


def moderate(store, word_id, moderator, decision):
    allowed = {"approve": ("pending", "approved"), "reject": ("pending", "rejected"), "withdraw": ("approved", "withdrawn")}
    if decision not in allowed:
        raise RuleError("Choose approve, reject or withdraw.")
    before, after = allowed[decision]
    with store._db() as db:
        db.execute("BEGIN IMMEDIATE")
        store._require(db, moderator, "moderator")
        word = store._one(db, _COUNTED + "WHERE w.word_id=?", (word_id,), "Word not found.")
        if word["status"] != before:
            raise RuleError("This word was already reviewed.")
        if decision == "approve":
            if word["disagrees"]:
                raise RuleError("A student disagrees with this meaning, so it can't be approved.")
            if word["agrees"] < CONFIRMATIONS_NEEDED:
                raise RuleError(f"This word needs {CONFIRMATIONS_NEEDED} student checks. It has {word['agrees']}.")
            if db.execute("SELECT 1 FROM words WHERE term=? AND status='approved'", (word["term"],)).fetchone():
                raise RuleError("This word already has a meaning. Take that one down first.")
        db.execute("UPDATE words SET status=?, reviewer_id=?, reviewed_at=? WHERE word_id=?",
                   (after, moderator, _now(), word_id))


def board(store):
    with store._db() as db:
        return [dict(row) for row in db.execute(
            _COUNTED + "WHERE w.status IN ('pending','approved') ORDER BY w.created_at DESC, w.rowid DESC LIMIT 200")]


def in_full(store, text):
    """The message with checked new words replaced by their meaning."""
    if not isinstance(text, str):
        return text
    try:
        with store._db() as db:
            learned = dict(db.execute("SELECT term, meaning FROM words WHERE status='approved'").fetchall())
    except sqlite3.Error:
        return text
    latin = [re.escape(term) for term in learned if term.isascii()]
    chinese = sorted((re.escape(term) for term in learned if not term.isascii()), key=len, reverse=True)
    rules = ([rf"(?<![\w@./-])(?:{'|'.join(latin)})(?![\w@/-]|\.\w)"] if latin else []) + chinese
    if not rules:
        return text
    new = re.sub("|".join(rules), lambda m: learned[m[0].casefold()], text, flags=re.IGNORECASE)
    return new if len(new) <= 500 else text


def question_about(text, reply):
    """Which word to ask the student about, only when the chat had no answer."""
    if reply["status"] == "answered" or not isinstance(text, str) or campus.is_sensitive(text):
        return None
    return unknown_word(text)
