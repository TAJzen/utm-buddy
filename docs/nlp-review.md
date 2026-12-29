# NLP completion review

The shared backend runs the standard-library TF-IDF similarity classifier and endpoint rules. The logistic regression and local translation models are evaluation experiments. The browser UI and route planner are absent from the current integration branch.

## Reproduce

Run from the repository root with Python 3.12.

```sh
python3 -B -m unittest discover -s tests -v
python3 -m venv .venv-evaluation
.venv-evaluation/bin/python -m pip install -r requirements-evaluation.txt
.venv-evaluation/bin/python tests/run_nlp_review.py
python3 -B -m src.service "Nak pergi library from KDSE"
python3 -B -m src.demo
```

## Results

The existing labelled dataset supplies 30 English training questions and 10 English test questions, two per intent. Question families stay in their provided splits. Validation data were unused. Logistic regression uses fixed default parameters and word unigrams and bigrams. All three methods use the same held-out questions. The similarity parser uses its existing 20 fixture seeds, while logistic regression trains on the provided 30 examples. This compares the available implementations with different training material. Peer review of labels remains pending.

| Method | Accuracy | Macro-F1 |
| --- | --- | --- |
| Current shared parser | 50% | 0.422 |
| Keyword baseline | 80% | 0.793 |
| TF-IDF logistic regression experiment | 100% | 1.000 |

The logistic regression result is preliminary because the test set has only ten questions. A larger independent test set is needed before choosing it for the shared app. The current parser misses the P2 target of 0.80.

On 25 newly authored diagnostic questions, intent was correct in 19/25. By language, English scored 5/5, Malay 4/5, Mandarin 2/5, Indonesian 4/5 and mixed input 4/5. All five route cases had the expected intent and ordered endpoint fields, including the ambiguous-origin case. Six otherwise clear questions triggered unnecessary clarification. The questions were fixed before scoring this version. They have author-provided labels and need peer review.

The local NLLB rerun produced five outputs passing automatic checks and four English fallbacks across nine reply tests. The checks protect identifiers and numbers. Fluent reviewers still need to assess meaning. The shared backend returns English with reply_language set to en. The optional model remains separate from this backend.

## Shared handoff

The machine-readable report contains full parser and backend outputs for five demonstration questions.

For “Nak pergi library from KDSE,” understand() supplies intent route, origin PLACE_KDSE and destination PLACE_PSZ. answer_question() reaches the route branch but returns “Walking and bus directions are unavailable in this build.” There is no route-planner call yet.

For “Nak pergi library from KDSE or KTDI,” the destination stays PLACE_PSZ and the backend asks “Which UTM place are you starting from?”

The dietary meal and price examples return food and an honest fallback without menu or price evidence. Parking-fee questions now use general FAQ handling.

## Team handoff

- Tanzid must connect the directed route engine to the origin and destination fields, verify transfers and unreachable cases, and preserve clarification handling.
- Tarin must verify place aliases, add the SQLite knowledge and review workflow, and peer-check labels and source coverage. Existing five sourced directory records are connected.
- Faysal must call src.service.answer_question from the browser UI and test the displayed status, sources, routes and prompts.
- Shahtaj's runnable NLP handoff and measurements are available for review. Broader classification, Mandarin, language detection and reply meaning remain limits. Passing targeted regression questions does not establish general accuracy.

## Demonstration script

“My part turns a student's question into fields the rest of UTM Buddy can use. Here, ‘Nak pergi library from KDSE’ becomes a route request from KDSE to the library. A small TF-IDF classifier predicts the request type, and rules recognize place aliases and direction words. If two starting points are given, we keep the destination and ask which starting point to use. The shared backend receives these fields. The route engine still needs to be connected. I also compared our classifier with keywords and logistic regression and tested four languages plus mixed input. The current classifier needs better coverage, especially in Mandarin. We tested local pretrained models separately. The shared app currently runs our classifier and rules and returns English replies.”

## Shared integration verification

The remote heads were checked before this continuation: `p3/integration` was
`f2dc72b365af784028941cdcdbfb653fa9f1195d`, and the completed review was
`bdd1672f9649373c74dd1ee048a995bbee584201`. The review descends from that shared
head, so a fast-forward preserves all existing team commits. No newer routing,
SQLite or UI code was present on the remote branches inspected.

The review checkout passed 39 unit tests. Rerunning `tests/run_nlp_review.py` with
its existing Python 3.12 evaluation environment produced JSON equal to the
committed `evidence/nlp_review.json`. The integrated version also produces the
same evaluation JSON. No model, training examples, labels or split changed.
The new demo adds three integration tests, bringing the suite to 42 passing tests.
The NLLB model was not rerun in this continuation; its 5/9 result above remains
previously recorded evidence, not a new measurement.

`python3 -B -m src.demo` runs five prepared questions through the actual
`answer_question()` service and prints the NLP fields, handoff state and student
reply. [Recorded demo outputs](../evidence/p3_shared_demo.json) are runnable
integration examples, not an independent accuracy test. The diagnostic trace
reports this build's integration state; update it when the planner is connected.

| Input | What works | Student sees |
| --- | --- | --- |
| Nak pergi library from KDSE | route; PLACE_KDSE to PLACE_PSZ; no clarification | Walking and bus directions are unavailable in this build. |
| Nak pergi library from KDSE or KTDI | origin null; destination PLACE_PSZ retained | Which UTM place are you starting from? |
| Are halal and vegetarian meals available at Arked Cengal? | food; PLACE_ARKED_CENGAL; no clarification | Verified-answer fallback; no menu claim |
| Check my exam grades and CGPA | unsupported; no planner handoff | Verified-answer fallback |
| Who manages the campus shuttle service? | source-backed FAQ retrieval | UTM Fleet answer, source URL and check date |

For the first input, the available endpoint fields are
`{"origin_id": "PLACE_KDSE", "destination_id": "PLACE_PSZ"}`.
They are available for a future adapter, not an executed planner request.
`received_by_planner` is null and `planner_called` is false. Execution stops at
the final route fallback in `src.service._answer_question`, before any planner
call. The seven-field P2 answer contract is unchanged.

The sourced shuttle question still receives the NLP label `place` and a
clarification flag; the FAQ service matches its verified record before generic
clarification. Successful retrieval is not evidence of correct classification.
The 0.80 macro-F1 target remains unmet. Do not tune against the held-out questions
or describe this handoff as a completed route journey or final P3 release.

## Next connections for the shared app

- Tanzid: replace the final route fallback in `src.service._answer_question` with
  the agreed planner adapter, after the existing clarification checks. Consume
  `origin_id` and `destination_id` in that order. Confirm the P2 planner signature
  and return schema before adding transport modes. Use verified directed edges;
  test transfers and unreachable destinations. No fake route or planner stub is
  supplied here.
- Tarin: keep sourced retrieval behind the same entry point. Connect SQLite,
  missing-knowledge persistence and the reviewed contribution workflow. Null
  `gap_task_id` currently means no gap was saved. Verify aliases and independently
  review evaluation labels; directory records alone cannot answer menus or fees.
- Faysal: call `src.service.answer_question(text, language="auto")` from Streamlit.
  Display `answer`, `status`, actual `reply_language`, and source/check-date fields.
  Treat null routes and gap IDs as unavailable. Exercise all five demo examples
  through the browser once connected. Clarification currently needs a complete
  restated question; the backend has no conversation memory to resolve a bare
  follow-up such as “KDSE”.
- Shahtaj: explain TF-IDF similarity, direction rules, ambiguity and language
  limits using the demo. Arrange peer-reviewed development data and a larger
  independent final evaluation before selecting a different model. The final
  release tag, browser tests and full-system report remain team deliverables.
