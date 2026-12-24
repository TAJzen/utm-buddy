# UTM Buddy — NLP & Understanding Prototype

## P3 shared backend

For the current results and team handoff, read [NLP completion review](docs/nlp-review.md) first.

No packages or model downloads are needed for the shared backend. Its runtime
dependencies are documented in `requirements.txt`. Tests have passed on Python
3.9.6 and 3.12; use Python 3.12 for the separate evaluation environment.

Run the prepared questions, NLP fields and actual student replies:

```sh
python3 -B -m src.demo
python3 -B -m src.demo "Nak pergi library from KDSE"
```

The demo calls `src.service.answer_question`. Its handoff trace explicitly shows
that no planner receives a request yet. The trace is for explaining integration;
UI code should continue to call the service and display its normal answer fields.

Run from the project folder with Python 3:

```sh
python3 -B -m src.service "Who manages the campus shuttle service?"
python3 -B -m src.service "Nak pergi library from KDSE"
python3 -B -m unittest discover -s tests -v
```

The chat UI can call `from src.service import answer_question` and use
`answer_question(text, language="auto")`. The shared entry point runs the
classifier from the Shahtaj branch and uses Tarin’s seed records for sourced
directory answers in English. It returns the P2 fields for answers,
clarifications and fallbacks. Treat a null `route` or `gap_task_id` as
unavailable. Route calculation, SQLite review and the Streamlit screen are
pending. Replies are in English. The optional local route and translation
models are separate experiments documented in [the NLP handoff](docs/p3-nlp.md).

## Overview & Honest Scope
`src/understanding.py` implements the shared understanding function `understand(text, language="auto")` for the UTM Buddy prototype using **Python 3 standard library modules only** (`math`, `re`, `collections`, `typing`). It requires zero external packages, zero model downloads, and zero paid APIs.

- **Supported Evaluation Languages:** English (`en`), Malay (`ms`), Mandarin Chinese (`zh`), and Indonesian (`id`), plus manual language selection (`language="auto"|"en"|"ms"|"zh"|"id"`). It does **not** claim universal language support.
- **Supported Intents:** `faq`, `place`, `route`, `food`, and `unsupported`.
- **Fallback & Fixture Transparency:**
  - Neural translation (`NLLB-200`), `fastText`, and `scikit-learn` are **not** used in this lightweight prototype. Instead, language detection uses script/keyword heuristics (`FALLBACK_HEURISTIC`), non-English queries use a small phrase dictionary (`FALLBACK_LEXICAL_BRIDGE`), and intent scoring uses pure-Python TF-IDF cosine similarity over labelled seed examples (`FIXTURE_TRAIN_SAMPLES`).
  - Place aliases (`FIXTURE_PLACE_ALIASES`) and bus identifiers (`FIXTURE_BUS_ALIASES`) represent a small verified/fixture subset. Unrecognised campus locations return `null` IDs and set `clarification_needed: true` rather than inventing campus facts.

## Repository Layout
```text
utm-buddy/
├── src/             # understanding, shared service, FAQ, demo, translation experiment
├── tests/           # unit tests and separate evaluation scripts
├── data/            # sourced knowledge and labelled questions
├── evidence/        # measured outputs
├── docs/            # handoff, findings and provenance
└── requirements*.txt
```
