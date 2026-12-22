# P3 NLP handoff

Run `python3 -B -m unittest discover -s tests -v` from the repository root.

- `understand(text, language="auto")` keeps the P2 response fields. An explicit language selects the intended reply language without changing how the question is parsed.
- Tests cover English, Malay, Mandarin, Indonesian and mixed input. They also check that phrase replacement leaves place IDs and unrelated words intact.
- The current module uses language heuristics, a limited phrase dictionary and fixture-trained TF-IDF. The reply language field is a preference for the service. The module does not translate replies.
- The test cases are functional examples. Measure macro-F1 and language accuracy separately on fresh held-out questions.
- Next, use the team's verified place IDs and aliases.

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
