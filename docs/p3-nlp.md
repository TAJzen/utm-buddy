# P3 NLP handoff

Run `python3 -B -m unittest discover -s tests -v` from the repository root.

- `understand(text, language="auto")` keeps the P2 response fields. An explicit language selects the intended reply language without changing how the question is parsed.
- Tests cover English, Malay, Mandarin, Indonesian and mixed input. They also check that phrase replacement leaves place IDs and unrelated words intact.
- The current module uses language heuristics, a limited phrase dictionary and fixture-trained TF-IDF. The reply language field is a preference for the service. The module does not translate replies.
- The test cases are functional examples. Measure macro-F1 and language accuracy separately on fresh held-out questions.
- Next, use the team's verified place IDs and aliases and test a free translation method on the target laptop. Record the tool, model licence, time, and failure behaviour before enabling it.
