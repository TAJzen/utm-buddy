"""Small logistic-regression intent classifier. Standard library only.

Train again after changing data/intent_training.csv:
    python3 -B -m src.intent_model
"""

import argparse
import csv
import json
import math
import random
import re
from collections import Counter
from pathlib import Path

LABELS = ("faq", "place", "route", "food", "unsupported")
ROOT = Path(__file__).resolve().parents[1]
TRAINING = ROOT / "data" / "intent_training.csv"
MODEL = ROOT / "data" / "intent_model.json"
L2 = 0.0003
EPOCHS = 10


def features(normalised):
    """Count words, word pairs and Chinese characters in normalised text."""
    text = re.sub(r"\b(?:PLACE|DEMO)_[A-Z0-9_]+\b", " xplace ", normalised)
    text = re.sub(r"\bBUS_[A-Z0-9]+\b", " bus ", text).lower().replace("’", "'")
    tokens = re.findall(r"[a-z0-9]+|[\u4e00-\u9fff]", text)
    padded = ["<s>", *tokens, "</s>"]
    names = set(tokens) | {f"{a} {b}" for a, b in zip(padded, padded[1:])}
    # Word beginnings let "opening" and "opens" share evidence.
    names |= {f"{t[:4]}*" for t in tokens if len(t) > 4 and t != "xplace"}
    return names


def _softmax(scores):
    top = max(scores)
    values = [math.exp(s - top) for s in scores]
    total = sum(values)
    return [v / total for v in values]


class IntentModel:
    def __init__(self, bias, idf, weights):
        self.bias, self.idf, self.weights = bias, idf, weights

    @staticmethod
    def _vector(names, idf):
        known = {n: idf[n] for n in sorted(names) if n in idf}
        norm = math.sqrt(sum(v * v for v in known.values())) or 1.0
        return {n: v / norm for n, v in known.items()}

    def predict_proba(self, normalised):
        scores = list(self.bias)
        for name, value in self._vector(features(normalised), self.idf).items():
            for i, weight in enumerate(self.weights[name]):
                scores[i] += weight * value
        return dict(zip(LABELS, _softmax(scores)))

    @classmethod
    def train(cls, samples, l2=L2, epochs=EPOCHS, seed=6):
        """Fit with AdaGrad. Each intent has equal total weight."""
        named = [(features(text), LABELS.index(label)) for text, label in samples]
        frequency = Counter(n for names, _ in named for n in names)
        idf = {n: math.log((1 + len(named)) / (1 + c)) + 1 for n, c in sorted(frequency.items())}
        docs = [(cls._vector(names, idf), label) for names, label in named]
        per_label = Counter(label for _, label in docs)
        balance = {k: len(docs) / (len(per_label) * c) for k, c in per_label.items()}
        size = len(LABELS)
        weights = {n: [0.0] * size for n in idf}
        squares = {n: [1e-8] * size for n in idf}
        bias, bias_squares = [0.0] * size, [1e-8] * size
        order = random.Random(seed)
        for _ in range(epochs):
            order.shuffle(docs)
            for vector, label in docs:
                scores = [bias[i] + sum(weights[n][i] * v for n, v in vector.items()) for i in range(size)]
                errors = [(p - (i == label)) * balance[label] for i, p in enumerate(_softmax(scores))]
                for i, error in enumerate(errors):
                    bias_squares[i] += error * error
                    bias[i] -= 0.1 * error / math.sqrt(bias_squares[i])
                for name, value in vector.items():
                    row, square = weights[name], squares[name]
                    for i, error in enumerate(errors):
                        gradient = error * value + l2 * row[i]
                        square[i] += gradient * gradient
                        row[i] -= 0.3 * gradient / math.sqrt(square[i])
        return cls(bias, idf, weights)

    def save(self, path=MODEL):
        data = {
            "labels": LABELS,
            "bias": [round(b, 4) for b in self.bias],
            "features": {n: [round(self.idf[n], 4), *(round(w, 3) for w in row)]
                         for n, row in self.weights.items()},
        }
        Path(path).write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")

    @classmethod
    def load(cls, path=MODEL):
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        if tuple(data["labels"]) != LABELS:
            raise ValueError("Intent model labels do not match the app")
        rows = data["features"]
        return cls(data["bias"], {n: r[0] for n, r in rows.items()}, {n: r[1:] for n, r in rows.items()})


def read_training(path=TRAINING):
    from src.understanding import _normalise

    with Path(path).open(encoding="utf-8", newline="") as source:
        return [(_normalise(row["question"]), row["intent"]) for row in csv.DictReader(source)]


def main():
    argparse.ArgumentParser(description=__doc__).parse_args()
    samples = read_training()
    IntentModel.train(samples).save()
    print(f"Trained on {len(samples)} questions. Saved {MODEL.relative_to(ROOT)}.")


if __name__ == "__main__":
    main()
