"""Fix small typing mistakes in campus words, such as "libary" or "shutle"."""

import re
from difflib import get_close_matches
from functools import lru_cache

WORDS = (
    "library parking shuttle clinic counselling security printing hostel sticker calendar semester borrow "
    "breakfast dinner lunch vegetarian mosque airport parcel appointment accommodation international "
    "were there faculty computing college meranti cengal lestari perdana perpustakaan where what when open close from"
).split()


@lru_cache(maxsize=1)
def _known():
    from src.understanding import FIXTURE_PLACE_ALIASES, _classifier

    names = {word for alias in FIXTURE_PLACE_ALIASES for word in alias.split()}
    return {name for name in _classifier().weights if name.isalpha()} | names | set(WORDS)


def correct(text):
    def fix(match):
        word = match[0].casefold()
        if word in _known():
            return match[0]
        close = [w for w in get_close_matches(word, WORDS, n=3, cutoff=0.83) if w[0] == word[0]]
        return close[0] if close else match[0]

    return re.sub(r"(?<![\w@./-])[A-Za-z]{4,}(?![\w@/-]|\.\w)", fix, text)
