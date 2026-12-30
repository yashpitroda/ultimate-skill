# Development: review the code

A separate run. Do not ask the builder why.

- **Read:** `git diff <base branch>...HEAD`, the requirements, `plan.json`.
- **Judge:** correctness against the criteria, the project's rules, input handling, permissions, secrets, injection, missing or weakened tests, duplicate helpers or components, needless code.
- **Write:** `review.json`: `{"verdict":"pass"|"fail","findings":["file:line what breaks"]}`. Fail only for blocking findings.
- **Not yours:** running on int, saved evidence and deployment happen after this review. Never fail for their absence.
