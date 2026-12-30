# Release: final review

A separate run that looks for what falls between the areas. You fix nothing.

- **Read:** `requirements.md`, `stories.json`, `screens/`, `cases.json`, `report.json`, `evidence/`.
- **Judge:** does every criterion trace to a case, a result and evidence? Do the built screens match the design? Repeat up to five of the riskiest flows on int, and open evidence for a sample of passes.
- **Write:** `final-review.json`: `{"verdict":"pass"|"fail","about":"code"|"evidence","findings":["..."]}`. Use `evidence` when only the testing or its proof is at fault.
- **Commands:** one plain command at a time, with no `cd`, pipes or redirects.
