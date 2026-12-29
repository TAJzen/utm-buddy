"""Compare the old similarity classifier with the trained one on existing question sets.

The pending 50-question holdout (english_holdout_v2_review.csv) is deliberately not scored.
"""
import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import src.understanding as nlu

LABELS = nlu.INTENT_LABELS


class OldClassifier:
    """The earlier classifier read text after the phrase bridge, so apply it here too."""

    def __init__(self):
        self.model = nlu.StdlibTfidfIntentClassifier(nlu.FIXTURE_TRAIN_SAMPLES)

    def predict_proba(self, normalised):
        language = nlu._detect_language_fallback(normalised)[0]
        source = language if language in nlu.SUPPORTED_LANGUAGES else "en"
        return self.model.predict_proba(nlu._fallback_bridge_to_english(normalised, source))


def read(name):
    with (ROOT / "data" / name).open(encoding="utf-8", newline="") as source:
        return list(csv.DictReader(source))


def macro_f1(pairs):
    total = 0.0
    for label in LABELS:
        hits = sum(a == b == label for a, b in pairs)
        count = sum(a == label for a, _ in pairs) + sum(b == label for _, b in pairs)
        total += 2 * hits / count if count else 0.0
    return round(total / len(LABELS), 3)


def main():
    labelled = [r for r in read("labelled_questions.csv") if r["split"] == "test"]
    sets = {
        "labelled test, English": [(r["question"], r["intent"]) for r in labelled if r["language"] == "en"],
        "labelled test, ms/zh/id": [(r["question"], r["intent"]) for r in labelled if r["language"] != "en"],
        "p3_intent_fresh": [(r["question"], r["expected_intent"]) for r in read("p3_intent_fresh.csv")],
        "nlp_review, mixed languages": [(r["question"], r["intent"]) for r in read("nlp_review.csv")],
    }
    trained = nlu._classifier()
    report = {}
    for name, cases in sets.items():
        entry = {"questions": len(cases)}
        for version, model in (("old", OldClassifier()), ("new", trained)):
            nlu._CLASSIFIER = model
            pairs = [(intent, nlu.understand(question)["intent"]) for question, intent in cases]
            entry[version] = {"correct": sum(a == b for a, b in pairs), "macro_f1": macro_f1(pairs)}
        nlu._CLASSIFIER = trained
        entry["new_mistakes"] = [
            {"question": q, "expected": i, "predicted": nlu.understand(q)["intent"]}
            for q, i in cases if nlu.understand(q)["intent"] != i
        ]
        report[name] = entry
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
