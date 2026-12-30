# Spec: `/feature` command, V1

Status: replaced by [V2](2026-12-29-feature-v2-design.md).
Intent: [feature-command.md](../../intent/feature-command.md). Long-term direction: [ai-product-workflow.md](../../ai-product-workflow.md). Where they differ, this spec wins for V1.

## Objective

`/feature <request>` takes a medium-sized feature in an existing product from request to prod, in one open Claude Code session. The user answers opening questions and approves twice. The command does every handoff.

## How it works

The main session coordinates. Each job marked "run" is a new subagent with an empty context that gets only the inputs named here and returns a result or a blocker. Only the main session talks to the user, because subagents cannot ask questions.

| Step | Who | Does | Leaves behind |
| --- | --- | --- | --- |
| 1. Understand | Main session | Reads the relevant code and project rules, finds the project's commands, asks only what the code cannot answer | `state.json` |
| 2. Propose | Main session | Writes one page: problem, scope, left out, numbered criteria, screens, approach, code to reuse, risks | `page.md`, mockups |
| **Stop 1** | **User** | **Approves or corrects the page. No product code exists yet** | Approval in `state.json` |
| 3. Write cases | QA run | Turns every criterion into a test case, before any code | `cases.md` |
| 4. Build | Build run | Works test-first on a feature branch | Code, tests, commits |
| 5. Review | Review run | Judges the diff against the page, including security | Findings |
| 6. Test | Main session, then QA run | Main session deploys the branch to int; the QA run tests it there against `cases.md` | `report.md`, evidence |
| **Stop 2** | **User** | **Reads the report, tries int, approves prod** | Approval in `state.json` |
| 7. Release | Main session | Deploys the tested commit to prod, runs the smoke test, rolls back if it fails | Result in `report.md` |

### Rules

1. **Commands come from the project.** Step 1 finds how to test, run, deploy to int, deploy to prod, smoke-test and roll back. It asks for any it cannot find and never invents one. Without int or a rollback command, it says so before Stop 1 and does not release.
2. **Stop 1 covers what follows.** The page lists the commands that will run, including pushes and the int deploy, and any new dependency. It calls out sign-in, permissions, payments, personal data, data migrations and new outside services.
3. **Passing needs evidence.** Every criterion needs a screenshot, trace, response or test output from the tested commit. Without it, the result is "not tested". A skipped test is a failure.
4. **Failures go back automatically.** Review findings and QA defects go to a new build run, then the check runs again. After three rounds in either check, the user gets one message: the problem, what was tried, and the choices.
5. **Scope changes reopen Stop 1.** If building shows the page is wrong, the command stops and shows only what changed.
6. **Release what was tested.** The branch is updated from `main` before the final int test. If `main` or the branch moves afterwards, step 6 runs again. Commits that touch only `docs/features/` do not count, because saving the report must not invalidate it.
7. **Resume from files.** `/feature` with no request continues the unfinished feature from `state.json`, so a closed session or compacted context loses nothing that was saved.

### Limits of QA independence

QA writes its cases before the code exists. It receives the page, the cases and the int address, and its prompt forbids reading source code. V1 cannot technically block that reading. The evidence rule and the user's check at Stop 2 are the safeguards.

## Tech stack

Markdown prompts in one Agent Skill, run by Claude Code with its built-in general-purpose subagent. No service, database, dependency or script of its own. The skill's `compatibility` field says it needs Claude Code; Codex is untested.

## Commands

For the user:

| Type | Result |
| --- | --- |
| `/feature <request>` | Starts a feature |
| `/feature` | Continues the unfinished one |

The short name works when the skill folder is copied into the product's `.claude/skills/`, which the README already documents. A plugin install gives `/feature:feature`.

For this repository:

```bash
python3 scripts/validate.py
```

```bash
python3 -m unittest discover -s tests
```

```bash
claude plugin validate plugins/feature
```

```bash
claude plugin eval plugins/feature --no-publish --scaffold --allow-tools Bash Write Edit
```

## Project structure

In this repository, as `CONTRIBUTING.md` requires:

```
plugins/feature/
  .claude-plugin/plugin.json
  plugin.json
  skills/feature/SKILL.md            the steps, stops and rules
  skills/feature/references/         one prompt each: qa-cases, build, review, qa-test
  evals/stops-before-building/       prompt.md and graders/
```

Also changed: both marketplace files, the README table and `CHANGELOG.md`.

In the product using it, committed on the feature branch:

```
docs/features/<feature>/  state.json  page.md  cases.md  report.md  mockups/  evidence/
```

Evidence must not contain secrets or real user data.

## Code style

Short, direct prompts. Each run prompt states its inputs, output, limits, success and when to report a blocker:

```markdown
Inputs: page.md, cases.md, the int address, the commit ID.
Do not read source code or the diff.
Return: one row per case: ID, pass | fail | not tested, evidence path.
Success: every case has a row, and every pass has evidence.
Blocked: if int is unreachable, say so and stop.
```

The skill's `description` limits it to explicit requests, because the command can reach prod. It uses only the standard frontmatter keys that `validate.py` accepts.

## Testing strategy

| Level | Proves |
| --- | --- |
| `validate.py`, unit tests, `claude plugin validate` | The plugin is well formed |
| Eval `stops-before-building` | A request produces a page and stops, with no product code written |
| First real feature | The whole flow. Evals cannot prove this |

## Boundaries

- **Always:** follow the product's own `CLAUDE.md` and conventions, work on a branch, use separate runs for building and checking.
- **Ask first:** prod deploy (Stop 2), new dependencies and risky areas (Stop 1), anything outside the approved page.
- **Never:** deploy to prod without Stop 2, invent a deploy command, put secrets in files, weaken a test to make it pass, bypass permission prompts.

Normal permission settings still apply. To avoid a prompt for every command, the user runs in auto mode or allows the project's test and int commands beforehand.

## Success criteria

1. One real medium-sized feature reaches prod with one command and two approvals.
2. The user never picks a skill, moves context between steps or reminds it to test.
3. The user finds no bug in anything marked as passed.
4. Every criterion has evidence from the released code.
5. Closing the session mid-build and typing `/feature` continues from the last saved step.
6. The repository checks and the eval pass.

Blockers and permission prompts are counted during the first real run, to show where the user is still the glue.

## Out of scope (deferred)

| Idea | Why later |
| --- | --- |
| Running with the laptop closed, GitHub dispatcher | An open session is enough |
| Team ownership | One user first |
| New-product discovery and setup | The first use is an existing product |
| Polish for strangers, Codex support | Own use first |
| Four gates, and the Fix, Small and Full paths | Two stops and one path are enough to learn from |
| Claude Design sessions | They need the user for a separate session, which adds a handoff |
| Model choice per task, dollar limits | Attention is the main limit; measure cost first |
| Monitoring and watch periods after release | V1 ends at the prod smoke test |

## Open questions

1. Which product and feature goes first?
2. Does that product already have int, prod and a tested rollback?

Neither blocks building the command. Both block the first real run.
