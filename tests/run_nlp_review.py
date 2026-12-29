"""Evaluation only: run from the repository root with scikit-learn 1.7.2."""
import argparse
import csv
import json
import re

from run_intent_eval import ROOT, keyword_intent, score
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from src.service import answer_question
from src.understanding import FIXTURE_TRAIN_SAMPLES, _normalise, understand


def read_data(name):
    with (ROOT / "data" / name).open(encoding="utf-8", newline="") as source:
        return list(csv.DictReader(source))


def evaluate_english():
    data = read_data("labelled_questions.csv")
    splits = {}
    for row in data:
        if splits.setdefault(row["family_id"], row["split"]) != row["split"]:
            raise ValueError("Question family crosses split boundary")
    train = [r for r in data if r["split"] == "train" and r["language"] == "en"]
    # Compare after the same campus-alias normalization and case folding.
    def question_key(question):
        return tuple(re.findall(r"\w+", _normalise(question).casefold()))

    test_keys = {question_key(r["question"]) for r in data
                 if r["split"] == "test" and r["language"] == "en"}
    training_keys = {question_key(r["question"]) for r in train}
    seed_keys = {question_key(question) for question, _ in FIXTURE_TRAIN_SAMPLES}
    if test_keys & (training_keys | seed_keys):
        raise ValueError("A held-out English question matches a training question or fixture seed")
    model = make_pipeline(TfidfVectorizer(ngram_range=(1, 2)), LogisticRegression(max_iter=1000))
    model.fit([_normalise(r["question"]) for r in train], [r["intent"] for r in train])
    test = []
    for row in data:
        if row["split"] == "test" and row["language"] == "en":
            q = row["question"]
            test.append(dict(question=q, expected_intent=row["intent"], current=understand(q)["intent"],
                             keyword=keyword_intent(q), logistic=str(model.predict([_normalise(q)])[0])))
    return dict(train_count=len(train), held_out=test,
                scores={method: score(test, method) for method in ("current", "keyword", "logistic")})


def evaluate():
    english = evaluate_english()
    fresh = []
    for row in read_data("nlp_review.csv"):
        pred = understand(row["question"])
        expected_ids = (row["origin"] or None, row["destination"] or None)
        fresh.append(dict(**row, prediction=pred, intent_correct=pred["intent"] == row["intent"],
                          unnecessary_prompt=pred["clarification_needed"] and row["clarify"] == "0",
                          route_correct=(pred["intent"] == "route" and expected_ids ==
                                         (pred["origin_id"], pred["destination_id"]))
                          if row["intent"] == "route" else None))
    demos = []
    for q in ("Nak pergi library from KDSE", "Nak pergi library from KDSE or KTDI",
              "Are halal and vegetarian meals available at Arked Cengal?",
              "Are there vegan lunches at Arked Cengal and are they cheap?",
              "How much is the parking fee at Arked Meranti?"):
        demos.append(dict(question=q, understanding=understand(q), response=answer_question(q)))
    return dict(**english, fresh=fresh, demos=demos)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--english-only", action="store_true", help="Run the held-out English comparison only.")
    args = parser.parse_args()
    print(json.dumps(evaluate_english() if args.english_only else evaluate(), indent=2, ensure_ascii=False))
