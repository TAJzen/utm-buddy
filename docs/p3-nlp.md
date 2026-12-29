# P3 NLP handoff

Read [NLP completion review](nlp-review.md) for the current shared state and
reproduction commands. The measurements and intermediate failures below are
historical snapshots; later fixes and the held-out comparison are recorded there.

Run `python3 -B -m unittest discover -s tests -v` from the repository root.

- `understand(text, language="auto")` keeps the P2 response fields. An explicit language selects the intended reply language without changing how the question is parsed.
- Tests cover English, Malay, Mandarin, Indonesian and mixed input. They also check that phrase replacement leaves place IDs and unrelated words intact.
- The current module uses language heuristics, a limited phrase dictionary and fixture-trained TF-IDF. The reply language field is a preference for the service. The module does not translate replies.
- Next, use the team's verified place IDs and aliases.

## First intent evaluation

Run `python3 -B tests/run_intent_eval.py` from the repository root. The [question set](../data/p3_intent_fresh.csv) has 40 newly written English queries with eight per intent. The [JSON report](../evidence/p3_intent_eval.json) contains every prediction, per-intent precision and recall, and both confusion matrices.

This run scores the final intent from `understand()`, including its route rule, and counts clarification flags separately. The keyword baseline uses the same alias normalization, ordered keyword rules and an unsupported default. The questions and rules were set before scoring. The current classifier uses TF-IDF and cosine similarity over 20 examples. The logistic regression comparison specified in P2 is pending.

| Method | Accuracy | Macro-F1 | Route recall | Unsupported recall |
| --- | --- | --- | --- | --- |
| Current classifier | 22/40 (55%) | 0.535 | 7/8 | 3/8 |
| Keyword baseline | 26/40 (65%) | 0.661 | 4/8 | 8/8 |

Both missed the P2 macro-F1 target of 0.80. The baseline also marked 12 in-scope questions as unsupported. The classifier mislabelled a library coffee query as a place request and flights to Tokyo as a campus location. It flagged 11 of 18 wrong predictions and 8 of 22 correct predictions for clarification.

Add peer-checked examples of indirect FAQ, food and routing requests, plus out-of-scope requests with campus terms. Check whether generic phrases and campus aliases outweigh the request itself, and validate clarification and fallback rules on development data. Compare the P2 logistic regression model and the baseline on a separate, peer-reviewed set grouped by question family. This first English-only run is a diagnostic check. Multilingual intent and reply meaning still need separate testing.

## Mixed-language endpoint fix

The shared parser now assigns route endpoints using direction cues such as `from`, `dari`, `pergi`, `从` and `去`. “Nak pergi library from KDSE” now returns KDSE as the origin and the library as the destination. When a route has three or more recognized places, the parser asks for clarification because the interface supports two endpoints.

On [18 fresh hand-written questions](../evidence/p3_route_endpoint_regression.json), the correct route intent and ordered endpoints improved from 7/10 to 9/10 for complete routes. Matching intent, both endpoint fields and the expected clarification flag improved from 7/18 to 13/18 overall. Two complete routes still triggered extra confirmation, and an indirect “is my starting point” question was classified as a place lookup. An alternative-origin question correctly triggered clarification but lost the known destination. A food question about two locations also triggered unnecessary clarification.

The follow-up keeps the known endpoint when the other endpoint has alternatives and asks only for the missing side. It also recognizes explicit “starting point” and “destination” phrases and skips confirmation when both roles are clear. The [follow-up results](../evidence/p3_route_clarification_regression.json) show 17/18 exact matches on the earlier cases (up from 13/18) and 15/16 on additional hand-written questions (up from 8/16). Exact matches include intent, ordered endpoints and the clarification flag. The parser still asks for both endpoints for “Which route takes me out of KTDI and drops me at the library?” and asks an unnecessary question about two cafeteria locations. These checks cover parsing and clarification. The shared app still needs the route engine to return journeys.

The next pass added pickup and drop-off phrasing and stopped asking students to pick one place when a food question names two recognized locations. The shared backend returns a fallback if it has no verified menu information. In the [route and food regression results](../evidence/p3_route_food_regression.json), exact matches rose from 32/34 to 34/34 on previous questions and from 3/15 to 13/15 on fresh questions. “Ferries me out of KDSE and lets me off beside the library” still misses both endpoints. A food question that names one recognized place and the unrecognized sports hall still skips clarification.

The next pass recognizes “ferries me out of” and “lets me off beside” as route cues. A food comparison with an unknown location keeps the known place and asks for the other location. It matched 49/49 earlier cases (up from 47/49) and 14/16 fresh questions (up from 5/16) in the [recorded comparison](../evidence/p3_route_unknown_place_regression.json). A single-location question about halal and vegetarian meals still triggers a prompt, and a question about vegan lunches and their price is still classified as an FAQ.

The food follow-up recognizes dietary options and meal prices at one known campus location. The backend returns a fallback when no verified price or menu record is available. The [evaluation](../evidence/p3_food_price_regression.json) matched 65/65 previous cases (up from 63/65) and 15/16 fresh questions (up from 8/16). The remaining fresh miss was a parking-fee question at Arked Meranti, which both versions classified as food.

## Local model experiment for route questions

Use [Ollama structured output](https://docs.ollama.com/capabilities/structured-outputs) with the pretrained [Qwen2.5 1.5B model](https://ollama.com/library/qwen2.5:1.5b). With Ollama running locally, run these commands from the repository root:

```sh
ollama pull qwen2.5:1.5b
python3 -B tests/run_route_model_smoke.py 'Nak pergi library from KDSE'
python3 -B tests/run_route_model_smoke.py
```

The script sends the question and its recognized fixture place IDs to the model, then checks the returned intent, origin and destination. The test scores both endpoints in order and includes missing, unknown and ambiguous places. The model download is about 1 GB. Inference runs on the machine hosting Ollama. The prototype's route calculation and campus records are separate from this standalone experiment.

In the [11-question smoke run](../evidence/p3_route_model_smoke.json), the model got 8/11 cases exactly right versus 5/11 for the current parser. On complete routes it got 6/7 right versus 3/7. It corrected “Nak pergi library from KDSE” but reversed the endpoints in “Saya di library, mau ke Arked Cengal.” It also treated a coffee question as a route. Validation rejected an endpoint that the model invented for an unknown destination. The smoke command writes the full comparison and exits with a failure status when a model response is rejected.

With the model already loaded, individual calls took 0.89–1.74 seconds on an Apple M2 Mac. This hand-written set is a diagnostic check. Before connecting the model to the app, test more mixed-language questions and check fallback behavior and latency on the machine that will host the demo.

## Optional offline reply translation

The experiment uses Meta's pretrained [NLLB-200 distilled 600M model](https://huggingface.co/facebook/nllb-200-distilled-600M), in a [CTranslate2 int8 conversion](https://huggingface.co/mydubber-org/nllb-200-distilled-600M-ct2-int8). The model card lists CC BY-NC 4.0. Keep this experiment within the research prototype and keep the model files out of Git.

From the repository root, using Python 3.12:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-translation.txt huggingface_hub
.venv/bin/hf download mydubber-org/nllb-200-distilled-600M-ct2-int8 --local-dir ../utm-nllb --include '*.json' '*.model' 'model.bin'
.venv/bin/python -B -m tests.run_translation_smoke ../utm-nllb
```

The one-time download is roughly 580 MB. Inference runs on the local CPU. Keep the English answer, citations and structured route data as the source of truth. Call `translate_answer(response, target, translator, protected_terms=...)` on an English response after retrieval or route calculation. Pass campus names that must stay exact. The wrapper preserves evidence, returns the actual reply language and retains the English original. A missing model, unsupported language, or changed protected text gives an English fallback.

The checks compare text and identifier counts. They cannot detect all changes in meaning. Before enabling this in Streamlit, have fluent reviewers check meaning, negation and natural wording on held-out replies for Malay, Indonesian and Mandarin. Use fixed localized labels with structured route fields for times and directions until route wording passes review.

### Local smoke run (CPU, Apple Silicon, Python 3.12)

| English reply | Malay | Indonesian | Simplified Chinese |
| --- | --- | --- | --- |
| UTM Fleet manages the campus shuttle buses. | Translated | Translated | English fallback |
| I do not have a verified answer for that question. | Translated | Translated | Translated |
| Take BUS-01 for 6 minutes. Change buses at stop C. | English fallback | English fallback | English fallback |

Five of nine outputs passed the automatic checks. Four fell back to English because protected text did not match. These are smoke-test outcomes, not a translation accuracy score. The Malay fallback wording softened “verified” into “certain,” an example of a meaning change the automatic checks missed.

The first run took 2.371 s including model loading. Subsequent requests took about 0.97–1.72 s. The separate unit suite covered missing-model fallback, changed IDs and numbers, and preservation of sources and route metadata.
