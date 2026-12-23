# UTM Buddy — Detailed Data Dictionary

## Scope

This document supports Section 4.2 of the Design report. The nine knowledge-record fields and five core routing fields follow the agreed team formats and Section 3.2. Other storage fields are proposed logical design fields for owner review, not a claim that SQLite tables have been implemented. PK = primary key; FK = foreign key. Types describe logical values; SQLite can store dates and timestamps as ISO 8601 TEXT, booleans as INTEGER, and JSON snapshots as TEXT.

All examples other than KB-001 are labelled synthetic design examples; they are not real student submissions, approvals or verified UTM transport data.


## 1. Places and aliases

| Field | Logical type / key | Description |
|---|---|---|
| place_id | TEXT, PK | Unique campus or demo location ID |
| name | TEXT | Display name |
| source_url | TEXT, nullable | Official source for a real place; null for synthetic examples |
| checked_at | DATE, nullable | Source check date; null for synthetic examples |
| status | TEXT | official, community_approved, pending, disputed, or synthetic_demo for demo graph only |

**Synthetic example (design only):**

```json
{
  "place_id": "A",
  "name": "Starting Point",
  "source_url": null,
  "checked_at": null,
  "status": "synthetic_demo"
}
```

## 1.1 Place aliases

| Field | Logical type / key | Description |
|---|---|---|
| alias_id | TEXT, PK | Unique alias identifier |
| place_id | TEXT, FK → Places | Referenced location |
| alias | TEXT | Recognised alternate name or expression |
| language | TEXT | Language code: en, ms, zh or id |

**Synthetic example (design only):**

```json
{
  "alias_id": "DEMO-ALIAS-01",
  "place_id": "A",
  "alias": "starting point",
  "language": "en"
}
```

## 2. Route links

| Field | Logical type / key | Description |
|---|---|---|
| link_id | TEXT, PK (proposed) | Unique edge identifier |
| from_id | TEXT, FK → Places | Directed origin ID |
| to_id | TEXT, FK → Places | Directed destination ID |
| mode | TEXT | walk or bus |
| service_id | TEXT, nullable | Bus service ID; null for walking |
| weight | REAL ≥ 0 | Non-negative route cost |
| cost_basis | TEXT (proposed metadata) | Meaning/unit of the cost; estimated_minutes for demo |
| source_url | TEXT, nullable (proposed metadata) | Evidence URL for verified links; null for synthetic examples |
| checked_at | DATE, nullable (proposed metadata) | Verification date; null for synthetic examples |
| status | TEXT (proposed metadata) | official, community_approved, pending, disputed or synthetic_demo |

**Synthetic example (design only):**

```json
{
  "link_id": "DEMO-EDGE-01",
  "from_id": "A",
  "to_id": "B",
  "mode": "walk",
  "service_id": null,
  "weight": 4,
  "cost_basis": "estimated_minutes",
  "source_url": null,
  "checked_at": null,
  "status": "synthetic_demo"
}
```

## 3. Knowledge records

| Field | Logical type / key | Description |
|---|---|---|
| id | TEXT, PK | Unique knowledge record ID |
| kind | TEXT | faq, place or food |
| title | TEXT | Record topic |
| answer | TEXT | Evidence-backed answer |
| source_url | TEXT | Source URL for approved information |
| checked_at | DATE | Verification date in YYYY-MM-DD format |
| status | TEXT | official, community_approved, pending or disputed |
| language | TEXT | Stored answer language; en in the current seed |
| place_id | TEXT, nullable, FK → Places | Associated location; null for the broad-category seed records, pending integration confirmation |

**Actual seed record (KB-001):**

```json
{
  "id": "KB-001",
  "kind": "faq",
  "title": "UTM Academic Faculties",
  "answer": "UTM provides a university-wide directory of faculties and schools including computing, electrical, civil, mechanical, chemical and energy engineering, science, education, management, business, artificial intelligence, built environment, and social sciences and humanities. Use the official directory to find the relevant faculty website. Confirm its campus before planning a journey.",
  "source_url": "https://www.utm.my/about/faculties/",
  "checked_at": "2026-12-18",
  "status": "official",
  "language": "en",
  "place_id": null
}
```

## 4. Community contributions (proposed)

| Field | Logical type / key | Description |
|---|---|---|
| contribution_id | TEXT, PK | Unique submission ID |
| contributor_id | TEXT, FK → Review Profiles | Pseudonymous demo contributor reference |
| gap_task_id | TEXT, nullable, FK → Gap Tasks | Related missing-knowledge task |
| kind | TEXT | route or food community contribution |
| place_id | TEXT, nullable, FK → Places | Relevant location if known |
| content | TEXT | Redacted suggestion |
| evidence | TEXT, nullable | Supporting source or observation reference |
| consent_ref | TEXT, nullable | Consent record reference; required for actual community publication |
| created_at | DATETIME | Submission time |
| status | TEXT | pending, community_approved, disputed, rejected, or withdrawn |

**Synthetic example (design only):**

```json
{
  "contribution_id": "DEMO-C01",
  "contributor_id": "DEMO-USER-01",
  "gap_task_id": "DEMO-G01",
  "kind": "food",
  "place_id": "A",
  "content": "Synthetic suggestion for review testing only.",
  "evidence": null,
  "consent_ref": null,
  "created_at": "2026-12-18T09:05:00+08:00",
  "status": "pending"
}
```

## 4.1 Review profiles (People; proposed)

| Field | Logical type / key | Description |
|---|---|---|
| contributor_id | TEXT, PK | Pseudonymous demo profile identifier, shared by contributor and moderator references |
| role | TEXT | contributor or moderator; restrict moderator-only decisions |
| declared_areas | JSON/TEXT | List of preferred location IDs or topic tags for task matching; empty list permitted |
| created_at | DATETIME | Demo profile creation time |

Profiles are demo identities only. No university login, student matric number or verified identity is collected.

**Synthetic examples (design only):**

```json
[
  {
    "contributor_id": "DEMO-USER-01",
    "role": "contributor",
    "declared_areas": ["A"],
    "created_at": "2026-12-18T08:30:00+08:00"
  },
  {
    "contributor_id": "DEMO-USER-02",
    "role": "contributor",
    "declared_areas": ["food"],
    "created_at": "2026-12-18T08:31:00+08:00"
  },
  {
    "contributor_id": "DEMO-MOD-01",
    "role": "moderator",
    "declared_areas": [],
    "created_at": "2026-12-18T08:32:00+08:00"
  }
]
```

## 5. Confirmations (proposed)

| Field | Logical type / key | Description |
|---|---|---|
| confirmation_id | TEXT, PK | Unique vote or review-input ID |
| contribution_id | TEXT, FK → Contributions | Contribution being assessed |
| contributor_id | TEXT, FK → Review Profiles | Pseudonymous confirming contributor reference |
| decision | TEXT | confirm or dispute |
| created_at | DATETIME | Date and time of the confirmation |

**Synthetic example (design only):**

```json
{
  "confirmation_id": "DEMO-V01",
  "contribution_id": "DEMO-C01",
  "contributor_id": "DEMO-USER-02",
  "decision": "confirm",
  "created_at": "2026-12-18T09:10:00+08:00"
}
```

## 6. Knowledge-gap tasks (proposed)

| Field | Logical type / key | Description |
|---|---|---|
| gap_task_id | TEXT, PK | Persistent task identifier returned when storage succeeds |
| question | TEXT | Redacted original question |
| normalised_text | TEXT | Normalised redacted question from NLP |
| language | TEXT | Input language if known |
| intent | TEXT | faq, place, route, food or unsupported |
| place_id | TEXT, nullable, FK → Places | Relevant location if available |
| origin_id | TEXT, nullable, FK → Places | Route origin if available |
| destination_id | TEXT, nullable, FK → Places | Route destination if available |
| reason | TEXT | Missing, stale, conflicting or uncertain evidence; reason must distinguish ambiguity from missing facts |
| created_at | DATETIME | Task creation time |
| status | TEXT | New, Under review, Resolved, Rejected or Duplicate |
| review_action | TEXT, nullable | Moderator review result or action |
| duplicate_of | TEXT, nullable, FK → Gap Tasks | Original task if a duplicate |

**Synthetic example (design only):**

```json
{
  "gap_task_id": "DEMO-G01",
  "question": "Where can I eat near the demo starting point?",
  "normalised_text": "where can i eat near the demo starting point",
  "language": "en",
  "intent": "food",
  "place_id": "A",
  "origin_id": null,
  "destination_id": null,
  "reason": "missing",
  "created_at": "2026-12-18T09:00:00+08:00",
  "status": "New",
  "review_action": null,
  "duplicate_of": null
}
```

The Design-phase task states (New, Under review, Resolved, Rejected and Duplicate) replace the Proposal-phase queue states (open, contributed, under review, approved/rejected). Contribution and knowledge-record approval remain separate from task status. Disputed contributions are excluded from retrieval.

## 7. Record versions (proposed)

| Field | Logical type / key | Description |
|---|---|---|
| version_id | TEXT, PK | Unique history entry ID |
| record_id | TEXT, FK → Knowledge Records | Record being updated |
| version_number | INTEGER ≥ 1 | Sequential number per record |
| snapshot | JSON/TEXT | Prior or published knowledge record snapshot |
| reviewer_id | TEXT, FK → Review Profiles | Restricted demo moderator identifier (role = moderator) |
| review_decision | TEXT | approve, correct, withdraw or rollback |
| reviewed_at | DATETIME | Review date/time |

**Synthetic example (design only):**

```json
{
  "version_id": "DEMO-VERSION-01",
  "record_id": "DEMO-KNOWLEDGE-01",
  "version_number": 1,
  "snapshot": {
    "status": "pending",
    "note": "Synthetic history example only; no approved seed record changed."
  },
  "reviewer_id": "DEMO-MOD-01",
  "review_decision": "withdraw",
  "reviewed_at": "2026-12-18T09:15:00+08:00"
}
```

## 8. Labelled-question dataset (Phase 2 starter)

The separate CSV file `data/labelled_questions.csv` contains authored student-style questions for intent and entity-extraction development. These are synthetic question examples, not collected student submissions, verified campus facts or runtime predictions. It contains 50 English questions (10 per intent) and 15 translations of five held-out English questions, one family per intent in Malay, Mandarin Chinese and Indonesian.

| Field | Logical type / key | Description |
|---|---|---|
| question_id | TEXT, unique | Unique dataset row identifier (e.g. Q-001) |
| question | TEXT | Original question text in the indicated language |
| intent | TEXT | Expected intent label: faq, place, route, food or unsupported |
| language | TEXT | Input language code: en, ms, zh or id |
| place_id | TEXT, nullable | Expected single-place fixture identifier, if known and applicable |
| origin_id | TEXT, nullable | Expected route origin fixture identifier, if known |
| destination_id | TEXT, nullable | Expected route destination fixture identifier, if known |
| family_id | TEXT | Groups questions with the same meaning, including translations and future paraphrases |
| split | TEXT | train, validation or test; all members of a family share one partition |

The CSV uses plain UTF-8. Empty identifier cells represent null values; all non-empty place and route endpoint IDs are drawn from the NLP fixture alias vocabulary. They are not verified route nodes, and no synthetic A–E routing IDs are used.

The English partition is 30 training, 10 validation and 10 test questions (60/20/20). The 15 translations belong to five English test families, giving 25 total test rows. Fit TF-IDF only on training data, tune on validation data, and keep test families out of training. The translations require fluent-speaker review. The complete 150-English-question dataset and 40 parallel multilingual test cases remain Phase 3 targets; this starter is not evidence that the macro-F1 or meaning-preservation targets have been achieved.

## Relationships and constraints

- Places have multiple aliases. Both route endpoints reference Places; B is the second synthetic graph node from Section 3.2. A direction is not assumed to be reversible.
- Knowledge records can reference a place, but category-wide FAQ/food/place-directory records may carry null. Confirm this retrieval convention with Tanzid.
- A gap task may receive multiple community contributions. A contribution may receive multiple confirmations, but a contributor may confirm/dispute a contribution only once; require two distinct eligible confirmations plus moderator approval for community route/food publication. **The person confirming must be different from the person who submitted it.** A single confirmation is insufficient. Enforce review-profile roles and check the submitter ID against every confirming ID.
- Knowledge records may have multiple versions. Enforce unique (record_id, version_number); the synthetic version references a hypothetical demo record, not an existing seed record.
- Only official and community_approved knowledge is eligible for normal retrieval. Pending or disputed data is excluded. Synthetic graph data is restricted to labelled demo use.
- Keep provenance (source URL or evidence reference), check date, and status with records. Store only redacted questions and necessary review metadata. Retention duration and moderator permissions must be agreed before deployment.

## Integration boundaries

- Preserve the shared runtime route fields `from_id`, `to_id`, `mode`, `service_id` and `weight`. Other route fields above are proposed persistence metadata; they need not change routing output.
- Place IDs: Shahtaj’s NLP branch uses campus-alias IDs such as `PLACE_PSZ`; these fixture aliases must be validated before use as real campus locations. Tanzid’s Section 3.2 explicitly uses the synthetic route graph A–E, so the synthetic examples deliberately retain A and B. Do not merge those identifiers with verified campus place IDs. Coordinate canonical campus IDs with Shahtaj and Tanzid before creating real route data.
- Preserve the nine seed knowledge fields exactly. No additional keys are required in the five-record JSON.
- Proposed storage fields for profiles, contributions, gaps, confirmations and versions must be checked with Shahtaj and Tanzid before implementing or changing database schema.
