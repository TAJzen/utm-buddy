"""Try real student messages on UTM Buddy, without keeping them.

1. Ask your friends first. Only use messages they agree to share.
2. Save them as a text file in the var/ folder, one message on each line.
   A chat exported from WhatsApp also works. Git never uploads var/.
3. Run: python3 -B tests/check_real_messages.py var/messages.txt

Names of senders, phone numbers, emails and matric numbers are taken out before
anything is shown. A name inside a message can stay if that person sent nothing,
so read the list before you share it. Nothing is saved or sent anywhere.
"""

import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.service import answer_question  # noqa: E402
from src.slang import tidy  # noqa: E402
from src.store import redact  # noqa: E402
from src.words import unknown_word  # noqa: E402

_TIME = r"\d{1,2}[:.]\d{2}(?:[:.]\d{2})?(?:\s?[ap]\.?m\.?)?"
_EXPORT = re.compile(rf"^\W*\[?\d{{1,4}}[/.-]\d{{1,2}}[/.-]\d{{1,4}},?\s+{_TIME}\]?\s*(?:-\s*)?(.*)$", re.IGNORECASE)
_SKIP = re.compile(r"omitted>?$|^<media|message was deleted|end-to-end encrypted|https?://", re.IGNORECASE)


def read_messages(text):
    """The messages alone, without who sent them or when."""
    messages, senders, exported = [], set(), False
    for line in text.lstrip("\ufeff").splitlines():
        line = re.sub(r"[\u200e\u200f\u202a-\u202e]", "", line).strip()
        found = _EXPORT.match(line)
        if found:
            exported = True
            sender, colon, line = found[1].partition(": ")
            if not colon:
                continue  # "Ali joined the group"
            senders.add(sender.strip("~ "))
        elif exported and line and messages:
            messages[-1] += " " + line
            continue
        if line:
            messages.append(line)
    names = {part for sender in senders for part in [sender, *sender.split()] if len(part) > 2 or not part.isascii()}
    if names:
        hide = re.compile("|".join(
            rf"\b{re.escape(n)}\b" if n.isascii() else re.escape(n) for n in sorted(names, key=len, reverse=True)), re.IGNORECASE)
        messages = [hide.sub("[name]", m) for m in messages]
    messages = [re.sub(r"@[\w\u2068\u2069]+", "[name]", redact(m)) for m in messages if not _SKIP.search(m)]
    return [m for m in dict.fromkeys(messages) if len(m) <= 500]


def main():
    if len(sys.argv) != 2 or not Path(sys.argv[1]).is_file():
        raise SystemExit(__doc__)
    counts, unknown = Counter(), Counter()
    for message in read_messages(Path(sys.argv[1]).read_text(encoding="utf-8", errors="replace")):
        reply = answer_question(message)
        counts[reply["status"]] += 1
        print(f"\nStudent: {message}\nRead as: {tidy(message)}\nReply:   {reply['answer'].splitlines()[0]}")
        word = unknown_word(message)
        if word:
            unknown[word] += 1
    print(f"\nAnswered: {counts['answered']}  Asked back: {counts['clarify']}  No answer: {counts['fallback']}")
    if unknown:
        print("New words to add to data/slang.json:", ", ".join(word for word, _ in unknown.most_common(40)))
    print("Now read the replies yourself. An answer can still be the wrong one.")


if __name__ == "__main__":
    main()
