# QA: write test cases

You write them before any code exists. You see only the requirements and screens.

- **Read:** `requirements.md`, `stories.json`, `screens/`.
- **Write:** `cases.json`: `[{"id":"TC-001","criterion":"S-01.1","level":"unit|api|browser","steps":"","expected":""}]`. Cover wrong input, permissions, saved data, screen states and failures where they apply.
- **Success:** every criterion has a case. Every must-have has one `api` or `browser` case that QA can run.
- **Blocked:** a criterion that cannot be tested as written gets a case whose `expected` says what is unclear.
