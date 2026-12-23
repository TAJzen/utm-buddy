# UTM Buddy — Source and Provenance Log

## 1. Verified seed records

Record IDs and source URLs correspond to `data/knowledge_seed.json`. The date records the source-content checks carried out on 18 December 2026, including the latest AI-assisted recheck of public official pages. For KB-001 the indexed official content was readable, but a direct page open failed. Fariha Ahmed Tarin is the assigned verification owner; independent team review is pending. `official` identifies university-source provenance, not a claim that every fact remains current indefinitely or that end-to-end retrieval has passed.

| Record ID | Official source / URL | Checked on | Evidence used | Reuse basis | Verification owner | Status and limitation |
|---|---|---|---|---|---|---|
| KB-001 | [Official UTM faculties page (university-wide directory)](https://www.utm.my/about/faculties/) | 2026-12-18 | Directory lists faculties and schools across academic disciplines. Confirm campus before route planning. | Public factual summary with attribution; no open reuse licence established | Fariha Ahmed Tarin | Official provenance; indexed official directory retrieved on 2026-12-18, but the direct page did not load. Direct access remains pending. |
| KB-002 | [UTM Unit Residen residential college directory](https://dvcdev.utm.my/hospitality/9255-2/) | 2026-12-18 | Lists ten residential colleges, their locations and room categories. | Public factual summary with attribution; no open reuse licence established | Fariha Ahmed Tarin | Official; Official page reviewed. Does not confirm current room availability or prices. |
| KB-003 | [UTM Fleet unit information](https://dvcdev.utm.my/utm-fleet/about-utm-fleet/) | 2026-12-18 | Confirms responsibility for campus shuttle services. | Public factual summary with attribution; no open reuse licence established | Fariha Ahmed Tarin | Official; Official page reviewed. No current route, stop, time or live feed verification. |
| KB-004 | [UTM Commercial arked, cafeteria and kiosk directory](https://dvcdev.utm.my/commercial/arked-kafeteria-kiosk/) | 2026-12-18 | Lists campus arkeds, cafeterias and kiosks. | Public factual summary with attribution; no open reuse licence established | Fariha Ahmed Tarin | Official; Official page reviewed. Does not confirm opening hours, menus or dietary suitability. |
| KB-005 | [UTM official phone directory](https://www.utm.my/directory/phonebook) | 2026-12-18 | Lists Johor Bahru contacts for university libraries, health centre, international office and other services. | Public factual summary with attribution; no open reuse licence established | Fariha Ahmed Tarin | Official; Johor Bahru entries reviewed. No personal contact details copied; opening hours are not verified. |

## 2. Additional and planned knowledge sources

| Source / data type | URL or collection method | Checked on | Use / permission | Owner | Status |
|---|---|---|---|---|---|
| Shuttle timetable | [UTM Fleet timetable](https://dvcdev.utm.my/utm-fleet/shuttle-time-table/) | 2026-12-18 | Historical timetable only (semester 1, 2023/2024); do not present as current | Tanzid Uddin | Excluded from current route data |
| Directed walking and bus links | Current official transport information and documented verification | Not yet verified | Record each edge, direction, service, cost basis, source and check date; obtain permission where required | Tanzid Uddin / Tarin | Planned; synthetic graph kept separate |
| Community route/food tips | Voluntary student submissions | Not collected | Consent, redaction, two independent confirmations and moderator approval before publication | Tarin / moderator | Planned; no consent or approval claimed |
| Labelled questions | `data/labelled_questions.csv` (AI-assisted authored examples for team review; not collected student questions) | 2026-12-18 | 50 original English questions and 15 translations; no private student queries; review labels and translations before final evaluation | Tarin / Shahtaj | Phase 2 starter prepared; 30 English train, 10 validation, 10 English test and 15 translations grouped with five test families. Structural checks passed; fluent review pending. 150 English questions and 40 parallel multilingual cases remain Phase 3 targets. |
| NLP fixture aliases and training samples | [Shahtaj branch: understanding.py](https://github.com/TAJzen/utm-buddy/blob/Shahtaj/src/understanding.py) | 2026-12-18 | Existing team implementation, 20 fixture training samples; seven alias IDs used in CSV; no exact normalized training-fixture matches | Shahtaj Zimly / Tarin | Reviewed; fixture IDs are not verified route nodes. Some wording is similar across distinct questions; final independent evaluation and semantic review are pending. |
| fastText language identification models | [Official model documentation](https://fasttext.cc/docs/en/language-identification) | 2026-12-18 | CC BY-SA 3.0; comply with attribution and share-alike requirements if used | Shahtaj Zimly | Planned, not used in current NLP proof of concept |
| NLLB-200 distilled 600M | [Official model card](https://huggingface.co/facebook/nllb-200-distilled-600M) | 2026-12-18 | CC BY-NC 4.0; noncommercial research use subject to licence and model limitations | Shahtaj Zimly | Planned, not used in current NLP proof of concept |

## 3. Maintenance rules

- Recheck records when sources change or a user or moderator reports stale or conflicting information.
- Do not publish pending or disputed community information. Use official sources for official facts.
- Keep the source URL, check date and review decision with each updated record; preserve version history when implemented.
- Never treat an accessible webpage as an automatically licensed dataset. Store limited factual summaries and attribution; obtain permission before broader reuse if needed.
- No current route or live bus data is inferred from the shuttle-service FAQ.
- Do not fit TF-IDF on validation or test families. The starter test questions have been inspected in a smoke test, so reserve independent held-out questions for final performance reporting. The unchanged classifier matched 25 of 50 English starter labels in the smoke test; this is not a final macro-F1 or multilingual evaluation result.

## 4. Integration note

These five broad category records intentionally use `place_id: null`. Category-level retrieval must be confirmed with the integration owner. Source validation is separate from chatbot retrieval and multilingual evaluation.
