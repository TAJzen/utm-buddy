"""Read messages the way students really type them.

"mcm mne nk g n28 dr kdse" becomes "macam mana nak pergi n28 dari kdse" before
anything else looks at it. Swear words are taken out so they cannot hide the
question, and the feeling behind them is kept. The words live in data/slang.json.
"""

import json
import re
from functools import lru_cache
from pathlib import Path

from src.spelling import correct

_DATA = json.loads((Path(__file__).resolve().parents[1] / "data" / "slang.json").read_text(encoding="utf-8"))
_SHORT = _DATA["short"]
_DROP = set(_DATA["drop"])
_CHINESE_LETTER = r"\u4e00-\u9fff"
_WORD = re.compile(r"(?<![\w@./-])[A-Za-z0-9]+(?![\w@/+-]|\.\w|')")
_TRADITIONAL = str.maketrans(_DATA["traditional"])


def _words(patterns):
    return re.compile(rf"(?<![a-z0-9_])(?:{'|'.join(patterns)})(?![a-z0-9_])", re.IGNORECASE)


_PHRASES = [(re.compile(pattern, re.IGNORECASE), new) for pattern, new in _DATA["phrases"]]
_CHINESE = [(re.compile(pattern, re.IGNORECASE), new) for pattern, new in _DATA["chinese"]]
_SWEARS = _words(_DATA["swears"]["always"])
_INSULTS = _words(_DATA["swears"]["insults"])
_ANIMALS = _words(_DATA["swears"]["animals"])
_REAL_ANIMAL = re.compile(_DATA["swears"]["animals_real"], re.IGNORECASE)
_CHINESE_SWEARS = re.compile("|".join(_DATA["swears"]["chinese"]))
_CHINESE_SHORT_SWEARS = _words(_DATA["swears"]["chinese_latin"])
_CHINESE_INSULTS = re.compile("|".join(_DATA["swears"]["chinese_insults"]))
_FEELINGS = {
    name: (_words([p for p in patterns if p.isascii()]), re.compile("|".join(p for p in patterns if not p.isascii())))
    for name, patterns in _DATA["feelings"].items()
}
_SARCASM = {name: re.compile(rule, re.IGNORECASE) for name, rule in _DATA["sarcasm"].items() if name != "about"}
_THANKS = re.compile(_DATA["thanks"], re.IGNORECASE)
_THANKS_CORE = re.compile(_DATA["thanks_core"], re.IGNORECASE)
_GREETING = re.compile(rf"(?:{_DATA['greeting']}|[\s!.,。！~👋😊])+", re.IGNORECASE)
# "kdse去图书馆" means "from KDSE to the library".
_CHINESE_TRIP = re.compile(r"^\s*(?:我)?(?:在)?\s*([A-Za-z][A-Za-z0-9 ]{1,20}?|图书馆)\s*(?:要|想)?\s*(?=[去到]\s*[A-Za-z图])")
# "kdse nak pergi meranti" leaves out "dari", as people do when they speak.
_MALAY_TRIP = re.compile(r"^((?:kolej )?[a-z][a-z0-9]*) (?=(?:nak|mahu|mau) (?:pergi|ke) \w)", re.IGNORECASE)
_NUMBERED = re.compile(r"([a-z]{3,})2")
_KEEP_NUMBER = {"week", "sem", "year", "level", "block", "blok", "minggu", "tahun", "bus", "bas", "part", "fasa", "phase", "gate", "kolej", "college"}


@lru_cache(maxsize=1)
def _malay_words():
    from src.understanding import _ID_WORDS, _MS_ID_WORDS, _MS_WORDS

    return _MS_WORDS | _MS_ID_WORDS | _ID_WORDS | {"sudah", "tahu", "kena", "apa", "macam", "saya", "aku", "gila", "kau"}


@lru_cache(maxsize=1)
def _places():
    from src.understanding import FIXTURE_PLACE_ALIASES

    return {alias for alias in FIXTURE_PLACE_ALIASES if alias.isascii()}


@lru_cache(maxsize=1)
def _english_words():
    from src.understanding import _EN_WORDS

    return _EN_WORDS | {"open", "close", "bus", "library", "class", "book", "go", "take", "need", "want", "choose"}


@lru_cache(maxsize=2)
def common_words(language):
    """Ordinary English ("en") or Malay ("ms") words."""
    path = Path(__file__).resolve().parents[1] / "data" / "common_words.json"
    return frozenset(json.loads(path.read_text(encoding="utf-8"))[language].split())


def _is_malay(words):
    """Is this message mostly Malay or Indonesian? One-letter forms like "x" and "g" depend on it."""
    full = [w for word in words for w in _SHORT["always"].get(word, word).split()]
    local = sum(w in _malay_words() for w in full) + sum(w in {"nk", "x", "yg"} for w in words)
    return local > 0 and local >= sum(w in _english_words() for w in full)


def _squash(word):
    """whereeee -> where. Real words never repeat a letter three times."""
    return re.sub(r"(.)\1{2,}", r"\1", word)


def _expand(text):
    """Write short forms in full. The language stays the one the student used."""
    malay = _is_malay([w.casefold() for w in _WORD.findall(text)])
    matches = list(_WORD.finditer(text))
    nearby = {}
    for before, match, after in zip([None, *matches], matches, [*matches[1:], None]):
        nearby[match.start()] = (before[0].casefold() if before else "", after[0].casefold() if after else "")

    def full(match):
        original, word = match[0], match[0].casefold()
        before, after = nearby[match.start()]
        if word in _places() or original.startswith(("PLACE", "DEMO", "BUS_")):
            return original
        if len(word) == 1 and before in {"bus", "bas", "block", "blok", "gate", "option"}:
            return original
        if word in {"dr", "doctor"}:
            # "dr kdse" is "dari KDSE". "Dr Azizah" is a person.
            return "dari" if word == "dr" and (after in _places() or after in {"sini", "sana", "kolej", "fakulti", "library", "rumah"}) else original
        if word not in _SHORT["always"] and not word.isdigit():
            word = _squash(word)
        table = _SHORT["malay" if malay else "english"]
        if word in table:
            if word in {"2", "no", "i"} and before.isdigit():
                return original
            return table[word]
        if word in _SHORT["always"]:
            return _SHORT["always"][word]
        if word in _DROP:
            return ""
        glued = re.fullmatch(r"x([a-z]{3,})", word)
        if glued and (_SHORT["always"].get(glued[1], glued[1]) in _malay_words()):
            return "tak " + _SHORT["always"].get(glued[1], glued[1])
        twice = _NUMBERED.fullmatch(word)
        if twice and twice[1] not in _KEEP_NUMBER and malay:
            return _SHORT["always"].get(twice[1], twice[1])
        if not malay and len(word) > 4 and word.endswith("in") and word not in common_words("en") and word + "g" in common_words("en"):
            return word + "g"  # workin -> working
        return original if word == original.casefold() else word

    return _WORD.sub(full, text)


def _strip_swears(text):
    chinese = re.search(f"[{_CHINESE_LETTER}]", text)
    text = _SWEARS.sub(" ", text)
    text = _INSULTS.sub(" ", text)
    if not _REAL_ANIMAL.search(text):
        text = _ANIMALS.sub(" ", text)
    if chinese:
        text = _CHINESE_INSULTS.sub("", _CHINESE_SHORT_SWEARS.sub(" ", _CHINESE_SWEARS.sub("", text)))
    return text


def _clean_spaces(text):
    text = re.sub(r"[^\S\n]+", " ", text)
    return re.sub(r" +(?=[?？!！.,，。\n]|$)", "", text).strip(" ,，")


@lru_cache(maxsize=512)
def tidy(text):
    """The same message in full words, without swearing. An ordinary message comes back unchanged."""
    new = text
    if re.search(f"[{_CHINESE_LETTER}]", text) or re.search(r"tushuguan|zenme|xswl", text, re.IGNORECASE):
        new = new.translate(_TRADITIONAL)
        new = _strip_swears(new)
        for pattern, replacement in _CHINESE:
            new = pattern.sub(replacement, new)
        if "从" not in new:
            new = _CHINESE_TRIP.sub(r"从\1", new)
    else:
        new = _strip_swears(new)
    new = _expand(new)
    for pattern, replacement in _PHRASES:
        new = pattern.sub(replacement, new)
    new = correct(new)
    trip = _MALAY_TRIP.match(_clean_spaces(new))
    if trip and trip[1].casefold() in _places():
        new = "dari " + _clean_spaces(new)
    new = _clean_spaces(new) if new != text else text
    return new if len(new) <= 500 else text


def sarcasm(text):
    """Praise next to a problem, such as "great, the bus is late again". Plain praise is taken at its word."""
    if _SARCASM["strong"].search(text):
        return True
    text = _expand(text)
    if _SARCASM["turned"].search(text):
        return False
    if re.search(r"[?？]", text) and not _SARCASM["again"].search(text):
        return False  # "Great! Is the library down the road?" only asks something.
    praise, bad = _SARCASM["praise"].search(text), _SARCASM["bad"].search(text)
    return bool(praise and bad) and max(bad.start() - praise.end(), praise.start() - bad.end()) <= 45


def feeling(text):
    """What the student seems to feel: "sad", "stressed", "angry" or None."""
    full = _expand(text)
    for name in ("sad", "stressed", "angry"):
        latin, chinese = _FEELINGS[name]
        if latin.search(full) or latin.search(text) or chinese.search(text):
            return name
    return "angry" if swears(text) or sarcasm(text) else None


def swears(text):
    """True for swear words and insults. A real pig or dog on campus does not count."""
    return _squeeze(_strip_swears(text)) != _squeeze(text)


def _squeeze(text):
    return re.sub(r"\s+", "", text)


def _without_particles(text):
    return _WORD.sub(lambda m: "" if _squash(m[0].casefold()) in _DROP | {"buddy", "utm"} else m[0], text)


def is_thanks(text):
    rest = _without_particles(_strip_swears(text)).strip()
    return bool(rest and _THANKS.fullmatch(rest) and _THANKS_CORE.search(rest))


def is_greeting(text):
    """Only a hello, such as "weh", "yo bro" or "在吗"."""
    rest = _without_particles(text)
    return not re.search(r"[?？]", text) and bool(_GREETING.fullmatch(rest) if rest.strip() else re.search(r"[A-Za-z]", text))
