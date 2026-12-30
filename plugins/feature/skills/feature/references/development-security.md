# Development: security check

One per feature, over the whole diff.

- **Read:** `git diff <base branch>...HEAD`, `threat-model.md`, `evidence/unit.txt` if present.
- **Judge:** authentication, authorisation, injection, secrets, personal data, new dependencies, unsafe migrations, each threat in the model.
- **Write:** `security.json`: `{"verdict":"pass"|"fail","findings":["file:line ..."]}`. Fail for high severity only. Int testing and saved evidence happen later; never fail for their absence.
