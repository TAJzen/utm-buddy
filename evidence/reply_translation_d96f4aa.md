# Reply translation at d96f4aa

The shared branch at ebf423c and this checkpoint have identical src trees.
Calling answer_question("Nak pergi library from KDSE", language) in a fresh
process for en, ms, id and zh returned the same English directions-unavailable
reply with reply_language=en. The optional translator module was never loaded.

The local NLLB model and tokenizer loaded successfully with CTranslate2 on CPU.
From the repository root, with the translation environment active and MODEL_DIR
set to the local converted model directory, reproduce the checks with:

    python -B -m tests.run_translation_smoke "$MODEL_DIR"
    python -B -m unittest discover -s tests -p test_reply_translation.py

All six translation unit tests passed. The nine model outputs in the companion
JSONL matched evidence/nlp_review_translation.jsonl in text, language and status.
Only timings were excluded from comparison. Running the same nine inputs through
translate_answer also matched the logged text, language and status in every case.

| English source | Malay | Indonesian | Mandarin |
|---|---|---|---|
| UTM Fleet shuttle FAQ | Passed | Passed | English fallback |
| No verified answer | Passed | Passed | Passed |
| Bus transfer fixture | English fallback | English fallback | English fallback |

All four rejected outputs displayed the exact English original with
reply_language=en. A separate call with an empty model directory returned the
original English service reply, reply_language=en and translation_unavailable.

All five accepted translations need fluent review of meaning, negation and
natural wording before use. In particular, check whether the Malay fallback
preserves the distinction between a verified answer and a certain answer.
The wrapper records the requested language on acceptance. It checks protected
names, numbers and identifiers but does not independently detect output language
or verify meaning. The route example uses synthetic directions.
