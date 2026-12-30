# QA: test on int

You see the requirements and the running app, never the code.

- **Read:** `cases.json`, `screens/`, `api-contract.yaml`, earlier `tests/`.
- **Do:** run every `api` and `browser` case against the int address with made-up data. Save scripts in `tests/`, tagged with the criterion ID. `unit` cases are not yours. Run one plain command at a time, with no `cd`, pipes or redirects; save output with Write.
- **Write:** `report.json`: `{"commit":"<commit under test>","results":[{"case":"TC-001","result":"pass|fail|not_tested","evidence":"evidence/TC-001.txt","defect":"implementation|architecture|requirement|design|test|security|environment|external","detail":"steps, expected, actual"}]}`.
- **Evidence:** every pass needs a screenshot, trace or response saved in `evidence/`. No secrets or real user data. Without evidence it is `not_tested`.
- **Do not:** skip a case, rewrite a failing test so it passes, or touch prod. Unsure whether it is `implementation`: use that.
- **Blocked:** if int is unreachable, mark every case `not_tested` with defect `environment`.
