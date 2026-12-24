"""Evaluation only: run from the repository root with scikit-learn 1.7.2."""
import csv
import json
from pathlib import Path

from run_intent_eval import ROOT, keyword_intent, score
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from src.service import answer_question
from src.understanding import _normalise, understand


def read_data(name):
    with (ROOT / "data" / name).open(encoding="utf-8", newline="") as source:
        return list(csv.DictReader(source))


def evaluate():
    data = read_data("labelled_questions.csv")
    splits = {}
    for row in data:
        if splits.setdefault(row["family_id"], row["split"]) != row["split"]:
            raise ValueError("Question family crosses split boundary")
    train = [r for r in data if r["split"] == "train" and r["language"] == "en"]
    model = make_pipeline(TfidfVectorizer(ngram_range=(1, 2)), LogisticRegression(max_iter=1000))
    model.fit([_normalise(r["question"]) for r in train], [r["intent"] for r in train])
    test = []
    for row in data:
        if row["split"] == "test" and row["language"] == "en":
            q = row["question"]
            test.append(dict(question=q, expected_intent=row["intent"], current=understand(q)["intent"],
                             keyword=keyword_intent(q), logistic=str(model.predict([_normalise(q)])[0])))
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
    return dict(train_count=len(train), held_out=test, scores={m: score(test, m) for m in
                ("current", "keyword", "logistic")}, fresh=fresh, demos=demos)


if __name__ == "__main__":
    print(json.dumps(evaluate(), indent=2, ensure_ascii=False))
