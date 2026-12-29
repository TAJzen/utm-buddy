"""Compare the branch's intent output with an English keyword baseline."""

import argparse
import csv
import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.understanding import FIXTURE_TRAIN_SAMPLES, INTENT_LABELS, _normalise, understand


# First matching rule wins. These are generic domain cues, not place-specific rules.
KEYWORD_RULES = {
    "unsupported": (
        r"\b(?:grades?|cgpa|tuition|password|weather|enrol(?:l)?|register|"
        r"attendance|book|reserve|order|pay|flights?|calculate)\b"
    ),
    "faq": (
        r"\b(?:opening hours|hours|open|closes?|what time|timetable|schedule|"
        r"wi[ -]?fi|contact|phone number|policy|allowed|rules?)\b"
    ),
    "route": r"\b(?:route|directions?|walk|transfer|take me|how (?:do i|to) get)\b|\bfrom\b.+\bto\b",
    "food": r"\b(?:food|eat|cafe|halal|meals?|breakfast|lunch|dinner|coffee|restaurants?)\b",
    "place": r"\b(?:where|located|location|find|map|building|address)\b",
}


def keyword_intent(question):
    normalized = _normalise(question).lower()
    for intent, pattern in KEYWORD_RULES.items():
        if re.search(pattern, normalized):
            return intent
    return "unsupported"


def read_cases():
    with (ROOT / "data/p3_intent_fresh.csv").open(encoding="utf-8", newline="") as source:
        cases = list(csv.DictReader(source))

    def question_key(text):
        return " ".join(re.findall(r"[a-z0-9_]+", _normalise(text).lower()))

    seed_keys = {question_key(text) for text, _ in FIXTURE_TRAIN_SAMPLES}
    seen_questions = set()
    seen_ids = set()
    for case in cases:
        identifier = case["id"]
        key = question_key(case["question"])
        if not key or not identifier or identifier in seen_ids or key in seen_questions:
            raise ValueError(f"Missing or duplicate evaluation case: {identifier}")
        if key in seed_keys:
            raise ValueError(f"Evaluation case matches a training seed: {identifier}")
        seen_questions.add(key)
        seen_ids.add(identifier)
    if {case["expected_intent"] for case in cases} != set(INTENT_LABELS):
        raise ValueError("Evaluation cases must cover all five intents")
    return cases


def score(cases, prediction_field):
    matrix = {actual: dict.fromkeys(INTENT_LABELS, 0) for actual in INTENT_LABELS}
    for case in cases:
        matrix[case["expected_intent"]][case[prediction_field]] += 1

    by_intent = {}
    for intent in INTENT_LABELS:
        correct = matrix[intent][intent]
        actual_count = sum(matrix[intent].values())
        predicted_count = sum(row[intent] for row in matrix.values())
        by_intent[intent] = {
            "correct": correct,
            "support": actual_count,
            "precision": correct / predicted_count if predicted_count else 0.0,
            "recall": correct / actual_count,
            "f1": 2 * correct / (actual_count + predicted_count),
        }
    correct = sum(record["correct"] for record in by_intent.values())
    return {
        "correct": correct,
        "accuracy": correct / len(cases),
        "macro_f1": sum(record["f1"] for record in by_intent.values()) / len(INTENT_LABELS),
        "by_intent": by_intent,
        "confusion_matrix_actual_to_predicted": matrix,
    }


def evaluate():
    cases = read_cases()
    for case in cases:
        prediction = understand(case["question"])
        case.update(
            classifier_intent=prediction["intent"],
            classifier_confidence=prediction["confidence"],
            clarification_needed=prediction["clarification_needed"],
            detected_language=prediction["detected_language"],
            keyword_intent=keyword_intent(case["question"]),
        )

    clarification_outcomes = Counter()
    for case in cases:
        clarification = "flagged" if case["clarification_needed"] else "unflagged"
        correctness = "correct" if case["expected_intent"] == case["classifier_intent"] else "wrong"
        clarification_outcomes[f"{clarification}_{correctness}"] += 1
    return {
        "dataset": "data/p3_intent_fresh.csv",
        "language": "en",
        "question_count": len(cases),
        "training_seed_count": len(FIXTURE_TRAIN_SAMPLES),
        "classifier": score(cases, "classifier_intent"),
        "keyword_baseline": score(cases, "keyword_intent"),
        "clarification_outcomes": dict(clarification_outcomes),
        "cases": cases,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="Write the complete JSON report to this file.")
    args = parser.parse_args()
    report_json = json.dumps(evaluate(), indent=2) + "\n"
    if args.output is None:
        print(report_json, end="")
    else:
        args.output.write_text(report_json, encoding="utf-8")


if __name__ == "__main__":
    main()
