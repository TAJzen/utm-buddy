"""Fix typing mistakes in campus words, from "libary" to "cnsling" and "regstration"."""

import json
import re
from functools import lru_cache
from pathlib import Path

WORDS = (
    "library parking shuttle clinic counselling security printing hostel sticker calendar semester borrow "
    "breakfast dinner lunch vegetarian mosque airport parcel appointment accommodation international "
    "were there faculty computing college meranti cengal lestari perdana perpustakaan where what when open close from "
    "internship supervisor registration register scholarship password assignment timetable schedule lecturer "
    "convocation graduation transcript certificate roommate homesick stressed depressed anxious emergency "
    "restaurant cafeteria convenience pharmacy laundry swimming stadium directions "
    "pensyarah penyelia pejabat fakulti kaunseling biasiswa peperiksaan pendaftaran asrama kecemasan keselamatan "
    "suicide suicidal kelulusan jadual konvokesyen latihan industri berapa bagaimana sekarang"
).split()
_OTHER = set(
    "because before after about please people library libraries hostels lecturers restaurants assignments classes "
    "there their then than they them these those here hear heard were wear warm weather whether other others "
    "register registered registering registrar industry industrial schedules scheduled closed closes closer opens opened opening "
    "lunches parks parked printer printers printed print clinics clinical pastor posture stickers stress stresses "
    "collage collages colleges facilities supervise supervision form forms farm firm free fresh frame when whenever whatever wheat wheel "
    "depress depression anxiety latih berapakah industries securely secured parcels borrowed borrowing borrower launch launching sinner winner "
    "launder swim swimmer direction directly directed director homework home homes compute computer computers computed".split()
)
_VOWELS = re.compile(r"[aeiou]")


@lru_cache(maxsize=1)
def _known():
    from src.people import name_words
    from src.understanding import FIXTURE_PLACE_ALIASES, _classifier

    names = {word for alias in FIXTURE_PLACE_ALIASES for word in alias.split()}
    # Real words that look like campus words, such as "three" and "there". They are never typos.
    slang = Path(__file__).resolve().parents[1] / "data" / "slang.json"
    real = set(json.loads(slang.read_text(encoding="utf-8"))["real_words"].split())
    return real | {name for name in _classifier().weights if name.isalpha()} | names | set(WORDS) | _OTHER | name_words()


def _skeleton(word):
    """The first letter and then the consonants without doubles, so cnslng matches counselling."""
    return re.sub(r"(.)\1+", r"\1", word[0] + _VOWELS.sub("", word[1:]))


def distance(a, b, limit):
    """Edits needed to turn a into b. Two swapped letters count as one. Stops once past the limit."""
    if abs(len(a) - len(b)) > limit:
        return limit + 1
    two_back, back = [], list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        row = [i]
        for j, y in enumerate(b, 1):
            cost = min(back[j] + 1, row[j - 1] + 1, back[j - 1] + (x != y))
            if i > 1 and j > 1 and x == b[j - 2] and a[i - 2] == y:
                cost = min(cost, two_back[j - 2] + 1)
            row.append(cost)
        if min(row) > limit:
            return limit + 1
        two_back, back = back, row
    return back[-1]


@lru_cache(maxsize=2048)
def _closest(word):
    # Longer words can hold more mistakes and still be clear.
    limit = 1 if len(word) < 7 else 2
    found = []
    for target in WORDS:
        if target[0] not in word[:2]:
            continue
        away = distance(word, target, limit)
        if len(_skeleton(target)) >= 4 and _skeleton(word) == _skeleton(target):
            away = min(away, 1)
        if away <= limit and away * 3 <= len(target):
            found.append((away, target))
    found.sort()
    # Two equally close words means it is a guess, so leave the word alone.
    if not found or len(found) > 1 and found[0][0] == found[1][0]:
        return word
    return found[0][1]


def correct(text):
    def fix(match):
        word = match[0].casefold()
        if word in _known():
            return match[0]
        close = _closest(word)
        return match[0] if close == word else close

    return re.sub(r"(?<![\w@./-])[A-Za-z]{4,}(?![\w@/-]|\.\w)", fix, text)
