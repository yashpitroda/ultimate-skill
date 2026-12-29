---
name: feature
description: Takes a feature in an existing product from request to prod, with approval before building and before prod. Use only when the user types /feature or explicitly asks to run the feature workflow. Not for bug questions, code review or ordinary coding requests.
license: MIT
compatibility: Needs Claude Code (subagents) and git. Codex is untested.
---

# Feature

You coordinate. Only you talk to the user. Each **run** is a new general-purpose subagent with an empty context: read its file in `references/` (next to this file), and give the subagent that text plus the inputs it names. Never pass it your conversation or your reasoning.

`/feature <request>` starts a feature. `/feature` alone resumes one.

## Resume

Look for `docs/features/*/state.json` in the working tree and on every `feature/*` branch (`git show <branch>:<path>`). Take the ones whose `status` is not `done`. One: switch to its branch and continue at its `step`. Several: ask which. None: say so and ask for a request. If an approval is missing, ask again; never assume it.

## Files

Everything is in `docs/features/<slug>/` on branch `feature/<slug>`: `state.json`, `page.md`, `mockups/`, `cases.md`, `report.md`, `evidence/`. Commit them as you go. No secrets or real user data in any of them.

`state.json`, updated after every step:

```json
{
  "status": "active | blocked | done",
  "step": 1,
  "branch": "feature/<slug>",
  "request": "",
  "commands": { "test": "", "run": "", "deploy_int": "", "deploy_prod": "", "smoke": "", "rollback": "" },
  "int_url": "",
  "rounds": { "review": 0, "test": 0 },
  "stop1": { "approved": false, "date": "" },
  "stop2": { "approved": false, "date": "", "commit": "" }
}
```

## Steps

1. **Understand.** If there are uncommitted changes, ask before doing anything. Create the branch, then `state.json`. Read the relevant code and the project's rules (`CLAUDE.md`, `AGENTS.md`, README, CI config). Find the commands above. Ask only what the code cannot answer. Ask for a missing command; never invent one. No int, or no rollback: say now that it will not be released. After step 5, run the tests, write `report.md`, set `status` to `blocked` with the reason, and stop.
2. **Propose.** Write `page.md`, one page: problem, scope, left out, numbered criteria (`C1`, `C2`, ... including failure cases), screens, approach, code to reuse, risks, new dependencies, and every command that will run, including pushes, the int deploy and how the branch reaches `main`. Call out sign-in, permissions, payments, personal data, data migrations and new outside services. Draw changed screens as simple HTML files in `mockups/`.

**Stop 1.** Show the page and ask the user to approve or correct it. End your turn. Write no product code and run no build before they approve.

3. **Write cases.** Run `references/qa-cases.md`. Save `cases.md`.
4. **Build.** Run `references/build.md`.
5. **Review.** Run `references/review.md` on the diff from `main`. Blocking findings: add 1 to `rounds.review`, send them to a new build run, review again.
6. **Test.** Merge `main` into the branch, run the project's tests, deploy to int. Save the test output of that commit in `evidence/` and fill the unit cases from it. Then run `references/qa-test.md` for the API and browser cases. Save all rows to `report.md` with the tested commit ID. On a failure: add 1 to `rounds.test`, new build run, review the fix diff, redeploy to int, test all cases again.

**Stop 2.** Only when every criterion passes with evidence from the tested commit. Give the report, the int address and the merge and prod commands. Ask the user to try int and approve prod. End your turn.

7. **Release.** `git diff --quiet <stop2.commit> HEAD -- . ':!docs/features'` must succeed. Fast-forward `main` to the branch, deploy that commit to prod, run the smoke test. If `main` cannot fast-forward, go back to step 6. If the smoke test passes, set `status` to `done`. If it fails, run the rollback command, set `status` to `blocked`, and tell the user that `main` still holds the change. Record the result in `report.md` either way.

## Rules

- A criterion passes only with a screenshot, trace, response or test output from the tested commit. Otherwise it is "not tested". A skipped test is a failure.
- A commit that changes anything outside `docs/features/` cancels the test results and the Stop 2 approval. Repeat step 6.
- If the page turns out wrong, stop, show only what changes, and get Stop 1 again. Set `stop1.approved` to false.
- After 3 rounds in review or in test, set `status` to `blocked` and send one message: the problem, what was tried, the choices.
- A run that reports a blocker: solve it from the project, or ask the user. Do not guess.
- Never deploy to prod without Stop 2, weaken a test to make it pass, or bypass a permission prompt.
