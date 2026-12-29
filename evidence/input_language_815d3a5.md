# Input-language replay at 815d3a5

All 25 calls to understand(question) with automatic language handling reproduced
the predictions in evidence/nlp_review.json (fresh section). The companion JSON
stores every original question, supplied label, ordered endpoints, expected
clarification flag, full actual prediction and individual error flags. Language
groups use the supplied input labels. This replay measures intent and parsing,
not language identification or reply translation.

| Input (5 each) | Wrong intent | Reversed endpoints | Unnecessary clarification | Missed ambiguity |
|---|---:|---:|---:|---:|
| English | 0 | 0 | 0 | 0 |
| Malay | 1 | 0 | 1 | 0 |
| Mandarin | 3 | 0 | 3 | 0 |
| Indonesian | 1 | 0 | 1 | 0 |
| Mixed | 1 | 0 | 1 | 0 |

Intent was correct on 19/25. Clarification was unnecessary on 6/23 labelled
clear inputs. Both labelled ambiguous inputs (mixed-language) triggered
clarification. The expected endpoint fields matched on all five route cases:
four complete ordered pairs and one unresolved origin with a known destination.
Only the four complete pairs can exhibit a literal reversal. Other endpoint
mismatches were counted separately (zero). Error columns may overlap.

Four unsupported requests were assigned campus intents. In Mandarin, the parser
also treated a library-hours question and a vegetarian-breakfast question as
routes. The labels are author-provided and the five examples per group give
limited coverage. Only mixed input exercises ambiguity in this set.

The five prepared backend handoff cases matched their saved parser and service
outputs, and the existing unit suite passed 42/42. No parser change was needed.
