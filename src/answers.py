"""Look up a campus answer. Every rule in a record's `match` list must be found.

Records live in data/answers.json. `official` records have a source page.
`demo` records are made-up sample content. They are only used when a caller
asks for them, and the reply always says so.
"""

import json
import re
from pathlib import Path

DEFAULT_ANSWERS = Path(__file__).resolve().parents[1] / "data" / "answers.json"


class AnswerBank:
    def __init__(self, path=DEFAULT_ANSWERS):
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        terms = data["terms"]

        def rule(pattern):
            expanded = re.sub(r"@([a-z]+)", lambda m: terms[m[1]], pattern)
            # Match from the start of a Latin word; Chinese has no word gaps.
            return re.compile(rf"(?<![a-z])(?:{expanded})")

        self.records = []
        for record in data["records"]:
            if record["status"] == "official" and not (record["source_url"] and record["checked_at"]):
                raise ValueError(f"Official answer has no checked source: {record['id']}")
            self.records.append((
                record,
                [rule(pattern) for pattern in record["match"]],
                rule(record["exclude"]) if record["exclude"] else None,
            ))

    def find(self, text, demo=False):
        """Return the most specific matching record.

        On a tie, real answers beat demo ones unless a demo record sets `prefer`.
        """
        query = re.sub(r"\s+", " ", text.casefold().replace("’", "'")).strip()
        best, best_rank = None, None
        for record, rules, exclude in self.records:
            is_demo = record["status"] == "demo"
            if is_demo and not demo:
                continue
            if (exclude and exclude.search(query)) or not all(r.search(query) for r in rules):
                continue
            rank = (record["prefer"], len(rules), not is_demo)
            if best is None or rank > best_rank:
                best, best_rank = record, rank
        return best
