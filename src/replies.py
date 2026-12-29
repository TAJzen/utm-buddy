"""Fixed replies in English, Malay, Mandarin and Indonesian (data/replies.json).

The translations were written ahead of time, so no model runs here. They are
drafts; fluent speakers still need to review them. For the English original,
call the service with language="en".
"""

import json
from pathlib import Path

REPLIES = Path(__file__).resolve().parents[1] / "data" / "replies.json"
_DATA = json.loads(REPLIES.read_text(encoding="utf-8"))


def say(key, language):
    """Return a fixed message such as a clarification question."""
    texts = _DATA["messages"][key]
    return texts.get(language, texts["en"])


def translate_answer(record, language):
    """Return (answer, language used). Untranslated records stay in English."""
    translated = _DATA["answers"].get(record["id"], {}).get(language)
    return (translated, language) if translated else (record["answer"], "en")
