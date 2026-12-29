# English classifier evaluation at checkpoint 15e6437

The original review at `bdd1672` is saved in `evidence/nlp_review.json`. The
English-only rerun of the models and data at `15e6437` is saved in
`evidence/english_classifier_15e6437.json`. All ten sets of predictions,
per-intent scores, confusion matrices and aggregate scores match the original.

The 50 supplied families each occur in exactly one split. The English rows
comprise 30 train, 10 validation and 10 test questions. The 10 test questions
(two per intent) were scored by all three methods. None matched an English
training question or parser fixture after alias, case and punctuation
normalization. Validation was unused.

| Method | Training material | Correct | Accuracy | Macro-F1 |
| --- | --- | ---: | ---: | ---: |
| Shared parser | 20 existing TF-IDF similarity fixtures plus hand-written rules | 5/10 | 50% | 0.422 |
| Keyword baseline | Fixed ordered rules, no fitted model | 8/10 | 80% | 0.793 |
| TF-IDF logistic regression | Word unigrams and bigrams fitted on 30 English training questions | 10/10 | 100% | 1.000 |

Only logistic regression reached the P2 macro-F1 target of 0.80 on this split.
These implementations use different training material. Ten questions with
labels awaiting peer review give limited evidence for choosing a deployed model.

Run from the repository root with Python 3.12 (verified on 3.12.14).
The requirements file pins scikit-learn 1.7.2.

```sh
python3.12 -m venv .venv-evaluation
.venv-evaluation/bin/python -m pip install -r requirements-evaluation.txt
.venv-evaluation/bin/python -B tests/run_nlp_review.py --english-only > /tmp/utm-english-rerun.json
cmp /tmp/utm-english-rerun.json evidence/english_classifier_15e6437.json
```
