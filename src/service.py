"""Shared entry point for UTM Buddy's chat UI and terminal demo."""

import argparse
import json

from src.faq import FaqService
from src.understanding import understand


def _without_evidence(status, answer):
    return {
        "status": status,
        "answer": answer,
        "reply_language": "en",
        "sources": [],
        "knowledge_status": None,
        "route": None,
        "gap_task_id": None,
    }


def _answer_question(text, language, faq):
    if not isinstance(text, str) or not text.strip() or len(text) > 500:
        return _without_evidence("clarify", "Enter a question of 1 to 500 characters.")

    understood = understand(text, language)
    if understood["intent"] == "route":
        origin = understood["origin_id"]
        destination = understood["destination_id"]
        if destination and not origin:
            return _without_evidence("clarify", "Which UTM place are you starting from?")
        if origin and not destination:
            return _without_evidence("clarify", "Where do you want to go?")
        if not origin and not destination:
            return _without_evidence(
                "clarify", "Which UTM place are you starting from, and where do you want to go?"
            )
        if understood["clarification_needed"]:
            return _without_evidence("clarify", "Please confirm your starting point and destination.")
        return _without_evidence("fallback", "Walking and bus directions are unavailable in this build.")

    return faq._answer(text, language, understood)


def answer_question(text, language="auto"):
    """Return the P2 response fields for a student question."""
    return _answer_question(text, language, FaqService())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("question")
    parser.add_argument(
        "--language", choices=("auto", "en", "ms", "zh", "id"), default="auto"
    )
    args = parser.parse_args()
    print(json.dumps(answer_question(args.question, args.language), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
