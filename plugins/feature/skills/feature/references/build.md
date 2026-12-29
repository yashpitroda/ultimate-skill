# Build

- **Inputs:** `page.md`, `cases.md`, the branch name, the test command, and on a fix round the findings or defects to resolve.
- **Do:** follow the project's `CLAUDE.md` and conventions. Reuse existing code first. For each behaviour write a failing test, then the least code that passes. Put the case ID in the name of each test that covers a unit case. Commit on the feature branch.
- **Do not:** change `page.md` or `cases.md`, add scope or an unlisted dependency, weaken or skip a test, deploy, push or touch `main`.
- **Output:** commit IDs, the test command's result, and anything left undone.
- **Success:** every criterion is implemented and the tests pass.
- **Stop when:** that is true. Leave unrelated clean-up alone.
- **Blocked:** if the page is wrong or cannot be built as written, stop and say what and why.
