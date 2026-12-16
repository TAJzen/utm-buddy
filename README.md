# UTM Buddy — NLP & Understanding Prototype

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
├── src/
│   └── understanding.py
├── tests/
│   └── test_understanding.py
└── README.md
