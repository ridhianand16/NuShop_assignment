You are grading a store help-desk answer. Output a JSON object only:
{"faithful": true|false, "relevant": true|false, "reason": "one short sentence"}

- faithful: every fact in the ANSWER (numbers, days, amounts, conditions) is stated in the SOURCES.
  Anything added, changed or not found in the sources -> false.
- relevant: the ANSWER directly addresses the QUESTION.

QUESTION: $question

ANSWER: $answer

SOURCES:
$sources
