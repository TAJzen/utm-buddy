# UTM Buddy: technical notes

For the simple overview, read the [README](../README.md).

## P3 shared backend

For the current results and team handoff, read [NLP completion review](nlp-review.md) first.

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
directory answers. It returns the P2 fields for answers,
clarifications and fallbacks. Treat a null `route` or `gap_task_id` as
unavailable. The route planner, SQLite review and screen described below are
connected. The optional local route and translation
models are separate experiments documented in [the NLP handoff](p3-nlp.md).

## Answers and trained classifier (28 December 2026)

See it on screen: run `python3 -B -m src.web`, then open http://127.0.0.1:8765.
It needs no installs. The chat is the main page, with the Student forum beside it. Team tools
holds Upload documents, Review and Progress.

- `src/routing.py`: Dijkstra route planner and next departures. Times come from the
  timetables UTM Fleet posted on Facebook on 5 October 2026 (in force from 12 October).
  Stops between the named ones come from its 2023 shuttle map. Both were read
  from pictures, so a person should check `data/route_links.json`. Public
  holidays and semester breaks come from `data/campus.json`. The A to E links are the design example.
  Walks were measured along OpenStreetMap paths (© OpenStreetMap contributors, ODbL)
  at 4.5 km/h, so minutes are estimates. KDOJ, V01 and L51 were not on that map, so
  they have buses but no walks. The planner joins walks and buses in one trip.
- `src/trips.py`: plans a trip by the clock: waiting, riding, walking and breaks. Times
  at stops between terminals are estimates, because UTM only prints terminal times.
  A student described the KDSE and KTR stops and the short walk from N01 to N28
  (`student_notes` in `data/route_links.json`). Those are not from UTM.
- Student shortcuts: after a route answer the chat asks if the student knows a quicker
  way. With walking minutes, an approved tip becomes a new link in the planner and can
  join any trip. Without minutes, it is shown as advice on that one trip. Two student
  checks and a moderator approval come first, and a moderator can take it down.
- `src/campus.py` with `data/campus.json`: offices, opening hours, which office handles a
  problem, the 2026/2027 academic calendar, Johor holidays and events. Hours that UTM does
  not publish stay `null`, and the reply says so. Events expire by date but new ones are
  added by hand. The calendar must be replaced each academic year.
- `data/student_life.json`: 49 study and student-life topics in four languages. Study rules
  come from the 16th edition of UTM's undergraduate academic regulations. Topics marked
  `ug` are skipped for postgraduate questions. Matching uses word rules, not a model, and
  the first matching topic wins, so keep narrow topics above broad ones.
- `src/people.py` with `data/people.json`: work details that UTM publishes on the Faculty of
  Computing staff list and UTM Scholar. Nothing comes from LinkedIn.
- `src/slang.py`: runs before everything else. It writes short forms in full, removes swear
  words, fixes typos (`src/spelling.py`) and notes the feeling. One-letter forms such as "x"
  and "g" change only in Malay messages. The words and their public sources are in
  `data/slang.json`; add a new word there. Reddit, and most Facebook and Instagram posts,
  could not be read. Feelings are matched by word lists, so sarcasm is missed.
- Sarcasm (`sarcasm()` in `src/slang.py`): praise counts as sarcasm only next to a problem, or
  with a fixed phrase such as "thanks for nothing". The rules were tuned on half of three public
  text collections and checked on the other half: 7 false alarms in 38,105 real messages. On the
  iSarcasmEval English test tweets it found only 4 of 200, with 3 false alarms in 1,200. So it is
  careful, and misses most subtle sarcasm.
- `src/words.py`: new slang from students. If the chat has no answer and exactly one word is
  unknown, it asks for the meaning. Two other students and a moderator must agree before it is
  used. A known word can't be given a new meaning. Chinese words are added on the forum page.
- `data/common_words.json`: ordinary words, so the chat doesn't ask about them. Built from the
  Malaysian Dataset (Apache-2.0) and the NUS SMS Corpus (Chen and Kan, 2013). Only single words
  were kept.
- `tests/check_real_messages.py`: tries a file of real messages and takes out senders' names,
  phone numbers, emails and matric numbers. It saves nothing.
- `src/forum.py`: unanswered questions become forum questions, without the asker's name. A
  reply counts its writer plus each student who agrees, minus two for each who disagrees.
  At 3 the chat shows it with a "not checked by UTM" label and a null `knowledge_status`.
  A near-copy of an earlier reply counts as agreeing. Official answers always come first.
  Safety, health, visa and scam questions never use student replies. With pretend logins,
  one person could agree several times, so real sign-in is needed before going online.
- `src/documents.py`: staff can upload Word or text files. After moderator approval the
  chat quotes the best matching passage. It does not rewrite or translate it, and it
  cannot read PDF files. This feature is not in the design document yet.
- `src/store.py`: SQLite storage in `var/utm_buddy.db` (not in Git) for unanswered
  questions, tips, checks, approvals and history. It has two fields beyond the data
  dictionary: `gaps.times_asked` and the link from a record to its tip and question.
- The Review page uses demo profiles without a login. Keep it on your own computer.
- The design document names Streamlit; this screen uses only the standard library.
- Task list: `data/progress.json`.

Try it in the terminal: `python3 -B -m src.chat`. Add `--real-only` to turn off sample answers.

- `data/answers.json`: 69 answers. 62 have an official or operator source page, and 7 are
  made-up samples with status `demo`. Demo replies start with "Demo answer" and
  have no source. They are off unless the caller passes `demo_answers=True`.
- `data/replies.json`: every answer and message in Malay, Mandarin and Indonesian.
  These translations are drafts; fluent speakers still need to review them. Tests
  check that contacts, prices, times and block codes match the English answer.
  Replies follow the question's language, or the `language` argument if set.
  Use `language="en"` for the English original. Short Indonesian questions that
  read the same in Malay get a Malay reply unless the student picks Indonesian.
- `data/intent_training.csv`: 830 questions in English, Malay, Mandarin and
  Indonesian. Most are drafted examples, not real
  student questions. Fluent reviewers still need to check them.
- `src/intent_model.py`: standard-library logistic regression. Retrain with
  `python3 -B -m src.intent_model`.
- `tests/run_classifier_comparison.py`: old against new classifier. Results are in
  `evidence/classifier_comparison.json`.

Limits: the four comparison sets were visible while the training questions were
written. Questions close to a test question were removed, but these scores are
not an independent test. On the 10-question English test the new score is 0.893.
Ten questions are too few to claim the 0.80 target. `data/english_holdout_v2_review.csv` has not been scored.
Its questions were also visible, so use fresh student questions for the final test.

`docs/nlp-review.md` and the section below describe the earlier classifier.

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
