# P3 contribution evidence

## Shahtaj Zimly Shiney — NLP and shared service handoff

Completed review: [bdd1672](https://github.com/TAJzen/utm-buddy/commit/bdd1672f9649373c74dd1ee048a995bbee584201).
Continuation branch: [shahtaj-p3-nlp-handoff](https://github.com/TAJzen/utm-buddy/tree/shahtaj-p3-nlp-handoff).

- Preserved the existing NLP, FAQ and experimental model history. Incorporated
  the completed NLP review into a branch descending from the shared backend.
- Added `src.demo` to show real service outputs and the unconnected planner
  boundary for clear routes, ambiguity, food, unsupported and sourced questions.
- Added three handoff regression tests and runtime dependency/setup notes.
- Reproduced the 39-test review and unchanged evaluation JSON; the continuation
  suite passes 42 tests. See `evidence/p3_shared_demo.json` and `docs/nlp-review.md`.
- The current parser still misses the P2 macro-F1 target. Routing, storage/review
  and browser UI remain team connections described in the handoff.

AI assistance in this continuation: Codex inspected code and the P3 report,
prepared the demo, tests and documentation, and ran verification commands.
Shahtaj remains responsible for reviewing and explaining the submitted material.
The team must confirm the instructor's AI-use policy and final disclosure.

This entry records available NLP evidence only; teammates should add their own
verified commits, tests and review links. No peer approval is claimed here.

## Shahtaj Zimly Shiney: app version of 28 December 2026

Branch: `shahtaj-answers-and-classifier`.

- Added the trained question classifier, saved answers, replies in four languages, the
  route and trip planners, SQLite storage and review, staff uploads, and the chat screen.
- Several of these parts belong to teammates in the plan. They are first versions for the
  person in charge to check, change or replace. No teammate review is claimed here.

## Shahtaj Zimly Shiney: campus knowledge and student forum, 28 December 2026

Branch: `shahtaj-campus-knowledge`.

- Added study and student-life answers, offices with opening hours, Computing lecturers,
  events, holidays and semester breaks, and the student forum with suggestions.
- Data and storage belong to Tarin, routes to Tanzid and the screen to Faysal. These are
  first versions for them to check. No teammate review is claimed here.

AI assistance for both 28 December entries: Claude Code wrote most of this code, the answers, translations, tests and
documentation, and read the bus timetables from UTM Fleet's pictures. Shahtaj directed the
work, tried the app and supplied campus knowledge about stops and walking routes.
