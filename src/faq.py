"""FAQ retrieval: the five starter directory records, then the wider answer bank."""

import json
import re
from pathlib import Path

from src.answers import AnswerBank
from src.replies import say, translate_answer
from src.understanding import _food_comparison

DEFAULT_SEED = Path(__file__).resolve().parents[1] / "data" / "knowledge_seed.json"
TOPICS = {
    "KB-001": r"\b(?:academic )?(?:faculties|faculty|schools) (?:directory|list)\b|\b(?:list|directory) of (?:utm )?(?:faculties|schools)\b",
    "KB-002": r"\b(?:residential colleges?|accommodation) (?:directory|list)\b|\blist (?:the )?(?:utm )?residential colleges\b",
    "KB-003": r"\bwho (?:manages|runs|operates) (?:the )?(?:campus |utm )?(?:shuttles?|shuttle (?:service|buses))\b",
    "KB-004": r"\b(?:cafeteria|cafeterias|dining|food|arked) (?:directory|list)\b",
    "KB-005": r"\b(?:student services|utm|campus) (?:phone |contact )?directory\b",
}


_BANK = AnswerBank()


class FaqService:
    def __init__(self, seed_path=DEFAULT_SEED, demo_answers=False):
        """`demo_answers=True` also allows sample answers, always labelled as demo."""
        self.demo_answers = demo_answers
        self.bank = _BANK
        records = json.loads(Path(seed_path).read_text(encoding="utf-8"))
        self.records = {
            row["id"]: row
            for row in records
            if row["status"] in {"official", "community_approved"}
            and row["language"] == "en"
            and row.get("source_url")
            and row.get("checked_at")
        }

    def _answer(self, text, understood):
        language = understood["reply_language"]

        def reply(status, answer, used_language=language, **fields):
            return dict({
                "status": status,
                "answer": answer,
                "reply_language": used_language,
                "sources": [],
                "knowledge_status": None,
                "route": None,
                "gap_task_id": None,
            }, **fields)

        def answered(record, prefix=None):
            answer, used_language = translate_answer(record, language)
            demo = record["status"] == "demo"
            return reply(
                "answered",
                (say(prefix, used_language) if prefix else "") + answer,
                used_language,
                knowledge_status="synthetic_demo" if demo else record["status"],
                **({} if demo else {"record_id": record["id"]}),
                sources=[] if demo else [{
                    "title": record["title"],
                    "url": record["source_url"],
                    "checked_at": record["checked_at"],
                }],
            )

        query = re.sub(r"\s+", " ", text.casefold()).strip()
        # A food comparison needs an answer for every place, which one record cannot give.
        found = None
        if not (understood["intent"] == "food" and _food_comparison(understood["normalised_text"])[0]):
            found = self.bank.find(text, demo=self.demo_answers)
        if understood["intent"] == "unsupported":
            if found and found["status"] != "demo":
                return answered(found, "how_to")
            return reply("fallback", say("scope", language))

        # Directory records cannot answer opening times, fees, or live travel questions.
        live_detail = re.search(r"\b(?:when|hours?|today|now|tonight|cost|fee|arrival|from .* to)\b", query)
        matches = [] if live_detail else [self.records[key] for key, pattern in TOPICS.items()
                   if key in self.records and re.search(pattern, query)]
        if len(matches) > 1:
            return reply("clarify", say("which_directory", language))
        if matches:
            return answered(matches[0])
        if found:
            return answered(found, "demo_label" if found["status"] == "demo" else None)
        if understood["clarification_needed"] and not live_detail:
            if (
                understood["intent"] == "food"
                and understood["place_id"]
                and _food_comparison(understood["normalised_text"])[1]
            ):
                return reply("clarify", say("which_other_place", language))
            return reply("clarify", say("which_place", language))
        if understood["intent"] == "place" and not understood["place_id"]:
            return reply("fallback", say("unknown_place", language))
        return reply("fallback", say("no_answer", language))

    def answer_question(self, text, language="auto"):
        # Keep the original FAQ entry point using the shared app pipeline.
        from src.service import _answer_question

        return _answer_question(text, language, self)


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Ask a source-backed FAQ in the UTM Buddy starter.")
    parser.add_argument("question")
    args = parser.parse_args()
    print(json.dumps(FaqService().answer_question(args.question), ensure_ascii=False, indent=2))
