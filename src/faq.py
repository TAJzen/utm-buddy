"""Starter FAQ retrieval for the team's five sourced directory records."""

import json
import re
from pathlib import Path

from src.understanding import _food_comparison

DEFAULT_SEED = Path(__file__).resolve().parents[1] / "data" / "knowledge_seed.json"
TOPICS = {
    "KB-001": r"\b(?:academic )?(?:faculties|faculty|schools) (?:directory|list)\b|\b(?:list|directory) of (?:utm )?(?:faculties|schools)\b",
    "KB-002": r"\b(?:residential colleges?|accommodation) (?:directory|list)\b|\blist (?:the )?(?:utm )?residential colleges\b",
    "KB-003": r"\bwho (?:manages|runs|operates) (?:the )?(?:campus |utm )?(?:shuttles?|shuttle (?:service|buses))\b",
    "KB-004": r"\b(?:cafeteria|cafeterias|dining|food|arked) (?:directory|list)\b",
    "KB-005": r"\b(?:student services|utm|campus) (?:phone |contact )?directory\b",
}


class FaqService:
    def __init__(self, seed_path=DEFAULT_SEED):
        records = json.loads(Path(seed_path).read_text(encoding="utf-8"))
        self.records = {
            row["id"]: row
            for row in records
            if row["status"] in {"official", "community_approved"}
            and row["language"] == "en"
            and row.get("source_url")
            and row.get("checked_at")
        }

    def _answer(self, text, language, understood):
        response = {
            "status": "fallback",
            "answer": "I don’t have a verified answer for that in the FAQ demo.",
            "reply_language": "en",
            "sources": [],
            "knowledge_status": None,
            "route": None,
            "gap_task_id": None,
        }
        query = re.sub(r"\s+", " ", text.casefold()).strip()
        if language not in {"auto", "en"} or understood["detected_language"] in {"ms", "zh", "id"}:
            return dict(response, answer="This FAQ demo returns English answers. Ask in English to try it.")

        # Directory records cannot answer opening times, fees, or live travel questions.
        if re.search(r"\b(?:when|hours?|today|now|tonight|cost|fee|arrival|from .* to)\b", query):
            return response
        matches = [self.records[key] for key, pattern in TOPICS.items()
                   if key in self.records and re.search(pattern, query)]
        if len(matches) > 1:
            return dict(response, status="clarify", answer="Which campus directory do you want?")
        if matches:
            record = matches[0]
            return dict(
                response,
                status="answered",
                answer=record["answer"],
                knowledge_status=record["status"],
                sources=[{
                    "title": record["title"],
                    "url": record["source_url"],
                    "checked_at": record["checked_at"],
                }],
            )
        if understood["clarification_needed"] and understood["intent"] != "unsupported":
            if (
                understood["intent"] == "food"
                and understood["place_id"]
                and _food_comparison(understood["normalised_text"])[1]
            ):
                return dict(response, status="clarify", answer="What's the name of the other campus location?")
            return dict(response, status="clarify", answer="Which UTM place or service are you asking about?")
        return response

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
