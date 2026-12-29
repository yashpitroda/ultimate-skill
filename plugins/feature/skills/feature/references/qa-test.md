# QA: test on int

- **Inputs:** `page.md`, `cases.md`, the int address, the commit ID, the evidence folder.
- **Do:** run every API and browser case against int with made-up data. Unit cases are not yours. Check int serves that commit if the project exposes it; if it cannot be checked, say so.
- **Do not:** read source code or the diff, edit product code or `cases.md`, or touch prod.
- **Output:** one row per case: ID, pass, fail or not tested, evidence path. For a failure add steps, expected and actual.
- **Success:** every API and browser case has a row, and every pass has evidence saved in the evidence folder, with no secrets or real user data.
- **Stop when:** they all have one.
- **Blocked:** if int is unreachable, say so and stop.
