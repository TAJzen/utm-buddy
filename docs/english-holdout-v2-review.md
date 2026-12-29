# Part 4 English label and holdout review

Reviewed the 65 supplied labels (50 families) in data/labelled_questions.csv and
the 25 language diagnostics in data/nlp_review.csv. The 50 supplied families
each stay in one split. No existing label was changed. Review questions:

- Q-004 asks where to check room categories. Keep FAQ if the label follows the
  information requested. Use place only when the user wants a physical location.
- Q-006 asks for a timetable source. Keep FAQ. A journey between two places is
  route, even if a shuttle is mentioned in both cases.
- Q-026 and Q-039 refer to Kolej 9 and 10. Confirm whether this is one named
  complex and whether the missing canonical ID is intentional. The intent and
  the availability of a canonical ID are separate decisions.
- Q-060 asks the bot to order and pay. Keep unsupported under the read-only scope.
  Asking where a meal is sold is food. Asking the bot to make the purchase is
  outside scope.
- In the diagnostic set, parking charges are FAQ even when a food court or
  library is mentioned. Asking where a food item is sold is food. Keep the mixed
  unknown-location comparison flagged for ambiguity if both locations matter.
  Ask fluent reviewers to check labels against the non-English wording.

The proposed English holdout, data/english_holdout_v2_review.csv, has 50
questions, 10 per intent. It uses new family IDs and a separate file. No
question duplicates another draft row or existing question CSV row after
case and punctuation normalization. That check does not detect paraphrases.
Reviewers should flag semantic overlap with older questions and fixtures,
especially food requests with different wording at the same venue. Replace
overlapping rows and freeze the approved file before anyone measures a model.
Two route cases deliberately offer alternative endpoints. This file scores
intent only. Endpoint ordering and clarification need separate tests.

Give a teammate the questions without the proposed intent column first. Ask
them to assign one of the five labels independently. Compare labels, record
disagreements and any replacements, and keep the approved holdout out of
training, development, and threshold tuning. Review purpose and wording only.
The questions do not assert that a service, facility or route exists. No
classifier predictions were generated for this draft.
