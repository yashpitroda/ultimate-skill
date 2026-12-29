# AI-driven product development workflow

Dec 29, 2026 · yash

## Summary

An engineer describes a feature with one command. The system studies the existing product, picks a path that matches the risk, builds and tests the feature, and returns evidence that it works. People decide at up to four gates.

- **Six phases:** intake, define, design, plan, build and verify, release and operate. Each phase ends with a result you can check, not with an agent saying it is done.
- **Six agents:** Product, Design, Architecture, Development, QA and Release. Writing and checking are always separate runs, so no run approves its own work.
- **Your decisions:** a Fix needs one approval, a Small feature two and a Full feature four. Automated checks run before each one reaches you.
- **Independence:** areas share files, not conversations. QA writes its cases before the code exists and never sees the code or Development’s reasoning.
- **Autonomy:** one script reacts to events and starts the next run at any hour. Nothing runs while there is no work.
- **Cost control:** scripts do everything that needs no judgment, and every run has a limit. The aim is the lowest total cost at the required quality, not the fewest tokens.

The workflow needs only Claude: Claude Design for screens and Claude Code for the rest. Codex is an optional second reviewer or tester.

This is a researched design that has not been run end to end. Prove one small feature by hand before automating anything.

## Workflow at a glance

Work moves in slices. A slice is a small set of user stories that can ship on its own. The phases below describe what must be true about the product; the agents are only how each phase gets done.

| Phase | Result | Ends with |
| --- | --- | --- |
| 1. Intake | The request, the parts of the codebase it affects, its risk and its path | You confirm the path |
| 2. Define | Problem, users, scope, testable criteria, success measure | Gate 1, Scope |
| 3. Design | Feasibility check, screens and states, usability evidence | Gate 2, Design |
| 4. Plan | Architecture, threats, API contract, tasks, QA’s test cases | Gate 3, Plan |
| 5. Build and verify | Working code on int, independent test results, fixed defects | Automated checks only |
| 6. Release and operate | Final review, deployment, monitoring, feedback | Gate 4, Release, then a watch period |

![Six phases: agents do the work, checks prove it, and you decide at four gates](ai-product-workflow.png)

Dashed boxes are scripts, which use no tokens.

### Checks first, then your decision

You approve the direction. You should never have to find out whether a file is missing or a test failed. Two kinds of check run first. Script checks always apply. On the Full path every gate also has a judgment check; the shorter paths skip it at Gates 1 and 4.

- **Script checks** prove facts, such as a missing ID, screen state or test result. They use no tokens.
- **Judgment checks** are a separate run with a fresh context. They catch unclear or weak work, but they can be wrong, so they inform your decision and never replace it.

| Gate | Script proves | A fresh run judges | You decide |
| --- | --- | --- | --- |
| 1. Scope | IDs link up, every story has criteria, every quality target has a number or “not needed” | Contradictions, vague criteria, missing failure cases | Is this the right problem, and was enough cut? |
| 2. Design | Every screen and state has a file, colour contrast passes | Whether each flow can be completed, consistency with existing screens | Would a user succeed? Is the usability evidence enough? |
| 3. Plan | Tasks cover every criterion, dependencies have no loops, every criterion has a test level | Architecture fit, task size, security gaps | Are the approach, risks, running cost and budget acceptable? |
| 4. Release | Tests, scans, speed targets, rollback rehearsal and monitoring all have evidence from the same commit | Whether requirements, screens, build and evidence agree | Is it safe to put in front of users? |

Each gate arrives as one pull request with a one-page summary that a script fills in. Merge to approve, or choose “Request changes” and write one sentence.

## How an engineer uses it

An engineer works with a product development assistant, not a set of agents. They describe what they want, answer a few questions and approve results. They never choose a skill, name an agent or move a file.

| Type this | What happens |
| --- | --- |
| `/feature <request>` | Starts from a sentence, a document or a GitHub issue link |
| `/feature` | Shows all work in progress and what is waiting for you |
| `/feature SL-03` | Opens the next step of that item, or takes a change to it in plain words |

The command is not built yet. It would ship from the `ultimate-skill` repository as one plugin. The first engineer runs `/feature:feature setup` once per repository, which adds the skill to the project. After that, everyone who opens the repository has the short `/feature` command without installing anything. A test here confirmed that a skill stored in a project gets the short name and receives the text typed after it.

### From request to production

```
You     /feature Let freelancers email an invoice to a client

Claude  I read the codebase first. Three things it could not tell me:
        1. Can the user edit the message before sending?
        2. Should a failed email be retried, or only reported?
        3. Who may send: the owner only, or team members too?

You     Yes. Report it. Owner only.

Claude  SL-03  Email an invoice
        Problem   Freelancers download each PDF and email it by hand.
        Scope     Send from the invoice page, edit the message, show failures
        Left out  Scheduled sending, attachments
        Affects   Invoice page, invoice API, new email service
        Reuses    Existing dialog, form fields and permission check
        Path      Full: sends client data to an outside service
        Start?

You     Yes

        ... you can close the window; later, a GitHub notification ...

GitHub  SL-03 is ready for Gate 1, Scope. 4 stories, 11 criteria.
        Checks: 6 of 6 passed. Merge to approve, or request changes.
```

Every later step follows the same pattern: one notification, one page to read, one decision.

| Moment on the Full path | What you do | Your time, estimated |
| --- | --- | --- |
| Request | Describe it, answer questions, confirm the path | 5 to 10 minutes |
| Gate 1, Scope | Read the stories and what was left out | 5 minutes |
| Screens | Run Claude Design with the prepared brief | 30 to 60 minutes; none if no screen changes |
| Usability evidence | Watch people use the main flows, if the risk calls for it | 1 to 3 hours for customer-facing work; otherwise a 10 minute walkthrough |
| Gate 2, Design | Read the evidence and approve | 5 minutes |
| Gate 3, Plan | Check the approach, risks and budget | 10 minutes |
| Build and verify | Nothing | 0 |
| Gate 4, Release | Read the report and try the app | 15 minutes |

### Three paths, chosen by risk

Fixed rules propose the path and give the reason. The engineer can always move to a longer one, never to a shorter one than the rules allow.

| Path | Use for | Approvals | Steps |
| --- | --- | --- | --- |
| Fix | A bug, or a small change to existing behaviour | 1: Release | Build, verify, release |
| Small | One feature that fits one task, on existing APIs | 2: Scope, Release | Define, write test cases, build, verify, release |
| Full | Anything larger or riskier | 4: Scope, Design, Plan, Release | All six phases |

These always take the Full path, however small they look: sign-in, permissions, payments, personal data, stored data formats, new or changed APIs, and new outside services. If a Fix or Small item turns out to touch one of them, it stops and moves to Full.

### How agents work in an existing codebase

An agent must not treat every feature as a new project. Three rules prevent that:

- **Map once, then look up.** Setup writes `architecture.md`: modules, conventions, reusable components, APIs, business rules, and how to run and test. The plan updates it on the Full path, and the build run does so on shorter paths when the structure changes. Agents read the parts they need, not the whole codebase.
- **Reuse before adding.** Every task in the plan names the existing code to reuse or extend. A new component, dependency or pattern needs a written reason, and the code reviewer checks it.
- **The repository’s rules win.** Agents follow its `CLAUDE.md` or `AGENTS.md`, its style and its test commands. Unrelated clean-up becomes a separate item.

### Working alongside the agents

- **Take a task yourself.** Assign it to yourself on GitHub and the system skips it. Your pull request gets the same checks, review and QA.
- **Correct an agent.** Push to its pull request or leave a review comment. The checks and review run again.
- **Change your mind.** Type `/feature SL-03 also allow a CC address`. You see which stories, screens, tasks and tests are affected before anything changes.
- **Stop.** Add the `paused` label. Finished work stays on the branch.
- **Work as a team.** Each item has one owner, who approves its gates. Items that change the same files run one after the other, and the later one is updated from `main` first.

### When something goes wrong

A blocked item sends one message with the problem, what was tried and the choices. Nobody has to read agent logs.

```
SL-03 is blocked in testing after 3 rounds.
Problem:  S-07.2 still queues the email when the address is invalid.
Tried:    2 fixes. Both changed the form, not the queue.
Choose:   1. Allow one more round, focused on the queue
          2. Take the task yourself (branch slice/SL-03)
          3. Drop S-07.2 from this release
```

### What setup does

1. Reads the codebase, records its current APIs in api-contract.yaml, and writes `architecture.md`.
2. Adds the skill, folders, GitHub workflow and pinned skill copies in one pull request for you to review.
3. Checks branch protection, int and prod, monitoring and required secrets, and lists what is missing. You add the secrets yourself.
4. For a new product, runs a 30 to 60 minute discovery session with you and writes `brief.md`.

## Six agents and their runs

An agent is a set of instructions, one skill pack and a list of files it may read and write. A run is one use of that agent with an empty context. One agent does several related jobs, but whoever writes something never checks it: the check is always a separate run that sees only the result.

| Agent | Area | Writing runs | Separate checking runs |
| --- | --- | --- | --- |
| Product | Design | Research, requirements and stories | Requirements check |
| Design | Design | Brief for the screens | Design check |
| Architecture | Development | Feasibility; architecture, contract and plan | Plan check |
| Development | Development | Build, one run per task | Code review, one per task; security check, one per slice |
| QA | QA | Test cases | Test run |
| Release | Outside all three areas | None | Final review |

That is 6 agents with 13 kinds of run, replacing 15 separate roles. The three areas keep their own files and responsibilities, and Release belongs to none of them so it can judge all of them.

The saving is mostly in fewer handoffs to build and debug. It is small in tokens, because building and reviewing code dominate the cost.

**Before any checking run,** scripts run the formatter, linter, type checker, tests, scanners and file checks. If one fails, the work goes back without paying for a reviewer. The code review is skipped for changes with nothing to judge, such as formatting or generated files.

**Every run is told five things:** what to produce, what it must not change, what counts as success, when to stop, and when to report a blocker instead of continuing.

## Design area

Design decides what to build and how it should behave. It finishes when someone who never met you could build and test the feature from its files.

| Run | Reads | Writes | Reuse |
| --- | --- | --- | --- |
| Discovery, with you, once per product | Your idea | `brief.md` | interview-me from agent-skills |
| Product: write | `request.md`, `brief.md`, `architecture.md` | `research.md`, `requirements.md`, `stories.json` | pm-skills |
| Product: check | The files above | `requirements-review.json` | Own short checklist |
| Architecture: feasibility | Approved requirements, `architecture.md`, the code | `feasibility.json` | Own short checklist |
| Design: brief | Approved requirements, `feasibility.json`, `DESIGN.md` | `flows.md`, `design-brief.md` | Own short prompt |
| Screens, with you | The brief | `screens/`, `DESIGN.md` | Claude Design |
| Design: check | `stories.json`, all of `design/` | `validation.json` | accessibility-auditor from agent-skills |

**Feasibility comes before the screens.** A short, read-only run answers five questions: can the current architecture support this, what are the technical limits, what outside services does it need, are there data or security concerns, and what would make it expensive? Its limits go into the design brief, so you do not spend an hour on screens that cannot be built. The full architecture still waits until Gate 2.

### Creating screens in Claude Design

[Claude Design](https://support.claude.com/en/articles/14604416-get-started-with-claude-design) makes the screens, and you steer it. It needs you there: Anthropic’s documentation says publishing designs is [off by default in unattended runs](https://code.claude.com/docs/en/artifacts), and a local test agreed. That fits, because taste is the part of the workflow where your judgment matters most.

1. **An agent prepares the brief.** `design-brief.md` lists every screen by ID, the states each one needs, and the stories it serves. You start with a finished brief instead of a blank page.
2. **Start the session.** Open Claude Code in the project and run `/design` with that brief. You can also start from a chat on claude.ai.
3. **Pick a direction.** Ask for two or three versions of the most important screen, and choose one before the rest are drawn.
4. **Refine.** Comment on a part, edit the canvas directly, or ask in chat. Finish only when every screen and state in the brief exists.
5. **Save the result to the repository.** Export the screens as HTML and PNG into `screens/`, named by ID, such as `SC-03-error.png`. Record the colours, type, spacing and design link in `DESIGN.md`.

The saved files are the approved design, not the link. Claude Design [has no version history yet](https://support.claude.com/en/articles/14604416-get-started-with-claude-design), and unattended agents may not be able to open a private design. Anthropic also offers “Hand off to Claude Code”, but does not document what it contains, so do not rely on it as the record.

From the second slice on, run `/design-sync` first if your product uses React components. New screens then start from what is already built. It works only in a local session.

### Reuse the design system

`DESIGN.md` lists the existing components, colours, type and spacing. The brief names which ones each screen should use. A new component needs a reason, and the design check flags screens that drift from the system.

### Usability evidence

An AI check finds missing states, broken flows, unclear wording and accessibility problems. It cannot show that real people will succeed. Match the evidence to the risk:

| Feature | Evidence before Gate 2 |
| --- | --- |
| Internal or low-impact | The design check, plus your own walkthrough |
| Customer-facing | Three to five representative users try the main flows on a clickable prototype |
| Customer-facing, and money, personal data or hard-to-undo actions | The same, repeated after the problems found are fixed |

The result goes into `usability.md`: what was tested, with how many people, and what changed. If you skip it, the file must say “skipped, because” with a reason, and Gate 2 shows that line. The number of people is my starting suggestion.

Before Gate 1 of a new product, also talk to about five target users or run a landing-page test. No agent can tell you that people want it.

### Ready and done

- **Ready to start:** the request is saved, open questions are answered and the path is confirmed.
- **Requirements done:** every story has testable criteria, including failures. Speed, security, privacy, accessibility and load each have a number or “not needed”. One success measure is named, with how it will be recorded.
- **Design done:** exported screens cover every story with its empty, loading, error and no-permission states, and usability evidence is recorded.

## Development area

Development turns approved requirements and designs into a reviewed, running build. It may not change a requirement or a design. If one is wrong, it records the problem and that part reopens.

| Run | Reads | Writes | Reuse |
| --- | --- | --- | --- |
| Architecture: plan | Approved requirements, `design/`, `feasibility.json`, `architecture.md`, the code | Updated `architecture.md`, `threat-model.md`, `api-contract.yaml`, `plan.json` | api-and-interface-design from agent-skills |
| Architecture: check | The files above | `plan-review.json` | Own short checklist |
| Development: build, per task | One task, its criteria, screens, contract section and named files | Unit and integration tests, code, one pull request | test-driven-development from Superpowers |
| Development: code review, per task | The diff, the task, its criteria | `reviews/T-001.json` | `/code-review`, or Codex as a second opinion |
| Development: security check, per slice | Scanner output, sensitive diffs, `threat-model.md` | `security.json` | Semgrep and Gitleaks first, then `/security-review` |

### What the plan must settle

- **API contract.** `api-contract.yaml` fixes each request, response and error before anyone codes. Frontend, backend and QA all work from it. Changing it later reopens Gate 3 for that part.
- **Data changes.** Migrations are added first and stay compatible with the old code. Old columns are removed only in a later slice. A rollback script can restore the previous code, but it cannot bring back deleted data.
- **Feature flags.** Use one for a risky or gradual release. QA tests with the flag on and off, and the plan names the slice that removes it.
- **Dependencies.** Versions are pinned. A new one needs a reason, a licence check and a clean vulnerability scan.
- **What to record.** The plan names the logs, metrics and alerts to add, including the success measure from Gate 1.

### Order inside a task

1. Write a failing test for the criterion.
2. Write the least code that passes.
3. Refactor while the tests stay green.
4. Run the scripts: format, lint, types, tests and secret scan.
5. Review the diff in a fresh context, without the builder’s explanation.
6. Merge into the slice branch when checks and review pass. After the last task, a script deploys the branch to int and runs the smoke tests.

A new product starts with the same tasks every time: repository, CI, int and prod, monitoring, and one trivial page deployed to int, promoted to prod and rolled back.

### Ready and done

- **Ready to build:** Gate 3 is approved. Each task fits one run and names its files, criteria, dependencies, existing code to reuse and difficulty.
- **Task done:** checks pass and the review has no blocking finding, within the round limit.
- **Build done:** all tasks are merged, int runs the result, and no high-severity security finding is open.

## QA area

QA answers one question: does the running product do what was approved? QA never edits product code, and Development cannot mark its own work as accepted.

| Run | Reads | Writes | Reuse |
| --- | --- | --- | --- |
| QA: write cases, before any code | Approved requirements and `design/` | `cases.json` | test-scenarios from pm-skills |
| QA: test | `cases.json`, screens, `api-contract.yaml`, int address, commit ID | `qa/tests/`, `report-1.json`, `evidence/` | Playwright generator agent |

### What keeps QA independent

- It never receives the code, the plan, the pull request text or Development’s reviews. The API contract is the one technical file it may read, because it needs real addresses and fields to test against.
- Cases come from the requirements and are fixed before the code exists.
- Every pass needs evidence: a screenshot, a trace or a response body. Without it, the result counts as not tested.
- A skipped test is a defect. Leave out Playwright’s healer agent, which may skip a test when it believes the feature is broken, and its planner, which writes tests from the finished app instead of the requirements.
- If a test itself is wrong, a new QA run corrects it with a reason, and the release report lists the change. A failing test can never be quietly rewritten to pass.

Anthropic saw the need for this directly. Its agents praised their own work, and even a separate evaluator [found real issues and then talked itself into approving them](https://www.anthropic.com/engineering/harness-design-long-running-apps). The evidence rule targets that failure.

### Test each criterion at the cheapest reliable level

Opening a browser to check every rule makes a suite slow, fragile and hard to debug. Each criterion in `cases.json` therefore gets a level.

| Level | Rough share | Use for | Written by |
| --- | --- | --- | --- |
| Unit and component | 60% | Calculations, validation rules, component behaviour | Development |
| Integration and API | 30% | Permissions, saved data, services, API errors | Development, plus QA’s own API checks |
| Browser | 10% | Main journeys, screen states, keyboard use, layout | QA, with Playwright |

The shares are an illustration, not a target.

**Development’s tests cannot prove a must-have on their own.** Every must-have criterion also needs one check that QA wrote, through the API or the browser. Playwright can do [both](https://playwright.dev/docs/api-testing). For email validation, unit tests cover the many invalid formats, and one QA check confirms that an invalid address shows the error and sends nothing. Other criteria may rely on a unit test that carries the criterion ID.

### Cover the full feature

For every story, QA covers each row below or marks why it does not apply.

| Area | What the tests do | Usual level |
| --- | --- | --- |
| Main flow | Complete the task from start to finish | Browser |
| Wrong input | Empty, invalid, too long, duplicate | Unit, plus one QA check |
| Permissions | Try each role, signed out, and another user’s data | API |
| Saved result | Confirm the change was stored and is still there later | API |
| Screen states | Reach empty, loading, error and no permission | Browser |
| Failures | Failed or slow requests, double clicks, expired session | API and browser |
| Connected features | Check what else should change, such as a total or an email | API |
| Devices and accessibility | Phone size, keyboard, automated accessibility scan | Browser |

**How coverage is proven.** Each test carries its criterion ID as a [tag](https://playwright.dev/docs/test-annotations), such as `@S-07.2`. A script compares Playwright’s [JSON report](https://playwright.dev/docs/test-reporters) and the unit test report with `cases.json`. A missing, skipped or failed test is a gap, and testing cannot finish while a must-have has one. A [flaky](https://playwright.dev/docs/test-retries) test, one that passes only on retry, is a defect.

### When tests run

| Moment | What runs |
| --- | --- |
| Every task pull request | Unit and integration tests for the affected code, plus the browser smoke tests |
| Every QA round | All QA tests, including earlier slices, in one browser |
| Before Gate 4, on the frozen commit | Everything, in Chromium, Firefox, WebKit and one phone size |
| Nightly, if `main` changed | Everything, plus slow tests such as load, on int when no item holds it |
| After release | Only smoke tests that are safe on real data |

Saved tests use no tokens but do use build minutes, so the widest run is kept for the release commit. The QA agent looks only at failures. If a slice has more than about 15 criteria, the test run is split by feature.

### What tests cannot settle

Payments, email and other outside services need the provider’s test mode plus one real check before launch. Full accessibility needs a manual check, because automated scans [find only some problems](https://playwright.dev/docs/accessibility-testing). Whether the feature feels right is yours to judge. Manual checks appear in `release-report.md` as done or not done.

### Where each defect goes

QA sets the type and a script routes it.

| Type | Meaning | Goes to |
| --- | --- | --- |
| `implementation` | Built differently from the approved files | Development |
| `architecture` | The approach itself cannot meet the criterion | Architecture, then Gate 3 for that part |
| `requirement` | A criterion is wrong, missing or unclear | Product, then Gate 1 for that part |
| `design` | A screen contradicts a story or misses a state | You, in Claude Design, then Gate 2 for that part |
| `test` | The test does not match the criterion | A new QA run |
| `security` | A security or privacy weakness | Development, then the security check again |
| `environment` or `external` | int, its test data or an outside service failed | One automatic retry, then you |

QA cannot see the code, so it files `implementation` when unsure. Development may change that to `architecture`, with a reason.

Each defect records its criterion, severity, steps, expected and actual result, evidence and commit. After three QA rounds on one slice, the item becomes `blocked` and comes to you.

### Reopen only what is affected

A defect never restarts a whole phase. Each approval stores a fingerprint of the exact files you approved. When a file changes, a script follows the ID chain and reopens only what depends on it.

Example: the wording of one button changes. The script finds screen SC-03, task T-012 and test TC-021. Those three are redone, you approve one screen, and every other approval stands. The full test run on the frozen commit still happens, so a wrong guess about the impact is caught before release.

## Release and operate

### Two environments: int and prod

Every product has exactly two deployed environments. Nothing reaches prod without passing on int first.

|  | int | prod |
| --- | --- | --- |
| Purpose | Integration, QA, final review and your own check | Real users |
| Deployed when | All tasks of an item are merged, after each fix round, and for the frozen version | You approve Gate 4 |
| Data | Made-up test data, reset by a script | Real data, backed up |
| Outside services | Test mode | Live |
| Secrets | Its own set | Its own set, readable only by the deploy script |
| Access | Your team and the QA and Release agents | Users; no agent has access |
| Tests | The full set | Only smoke tests that are safe on real data |

- **Build once, promote the same build.** The build that passed on int is the one that goes to prod. Only settings differ, and they come from environment variables listed in `.env.example`. If `main` changed after the freeze, the item is updated, frozen and tested on int again.
- **One item on int at a time.** An item holds int from its first deployment there until you decide Gate 4 or it becomes blocked. Others wait in line, so test results never mix two features. Building continues meanwhile.
- **Database changes run on int first.** The migration and the rollback are both rehearsed there.
- **Rollback on prod** redeploys the previous build. It does not wait for int.

Tests on a pull request run against a temporary copy inside the build job. It disappears when the job ends, so it is not a third environment.

### Final combined review

Before Gate 4, one fresh Release run checks that the requirements, approved screens, build and evidence all agree. Each area has checked its own work. This step looks for what falls between them.

1. **Freeze the version.** A script updates the slice branch from `main`, deploys it to int and records the commit and build. The complete test run happens on that commit, and every report must name it.
2. **Combine the records.** `traceability.json` links each requirement to its story, criterion, screen, task, test, result and evidence. Any empty cell is a finding.
3. **Run the release scripts.** They cover speed, load and accessibility targets, open security findings, and a rollback rehearsal on int.
4. **Compare the screens.** The reviewer sees each built screen beside its Claude Design export and checks content, layout, states and wording, not identical pixels.
5. **Try to prove QA wrong.** The reviewer repeats up to five of the riskiest flows and opens the evidence for a sample of passed criteria.

The reviewer writes `final-review.json`: ready or not ready, with reasons. It fixes nothing. Its findings become normal defects, and it rechecks only what changed. If the second review also fails, the item becomes `blocked`.

A script then builds `release-report.md`: what was built, what changed in the code, results for each criterion, open defects, corrected tests, security results, monitoring and rollback proof. Your own check takes about 15 minutes: read the report, then use the app on int for the two or three flows that matter most.

Fix and Small items skip the final review run. They keep the frozen commit, the scripts and your own check.

### After release

“The site is up” does not mean the feature works. Gate 4 shows what will be watched, the limits and who responds. For the invoice email feature:

| Watch | Example limit | If crossed |
| --- | --- | --- |
| Failed emails | Above 5% for 10 minutes | Turn off the flag or roll back, then alert the owner |
| Duplicate emails | Any | Turn off the flag or roll back, then alert the owner |
| Time to send | Above 30 seconds for most users | Alert the owner |
| Errors and response time across the app | Clearly worse than before the release | Roll back, then alert the owner |
| Success measure: invoices sent from the app | Set at Gate 1 | Review it at the end of the watch period |

The limits are examples. Your monitoring tool watches them, so no agent waits. The watch period is 24 hours for a Fix and 7 days otherwise, as a starting value. In an incident, roll back first. A new item then opens at once and takes the path its risk calls for, so sensitive fixes are not rushed. When the period ends, a script posts the results next to the goal from Gate 1. Unmet goals, usage and feedback become suggestions for the next slice, and you decide which to start.

### Yours to settle before the first real user

Test that a backup can be restored, and record how in `runbook.md`.

Pricing, terms of service, a privacy policy and tax setup are yours. Agents can draft them, but a qualified person should check the legal and tax items before Gate 4.

## Handoffs between areas

Agents never talk to each other. Each run reads named files, writes its result files and ends. Every file type has one owner, a version in Git and a schema or checklist that a script checks before the next run starts.

### Files and who may write them

```
product/  brief.md
          SL-01/  request.md  research.md  requirements.md  stories.json  requirements-review.json
design/   DESIGN.md
          SL-01/  flows.md  design-brief.md  screens/  validation.json  usability.md
tech/     architecture.md  api-contract.yaml  threat-model.md
          SL-01/  feasibility.json  plan.json  plan-review.json
                  reviews/T-001.json  security.json
qa/       tests/
          SL-01/  cases.json  report-1.json  evidence/
release/  SL-01/  traceability.json  final-review.json  release-report.md
ops/      deploy, smoke-test and rollback scripts, runbook.md
src/      code, unit and integration tests
```

Files directly under an area folder describe the whole product, and later slices update them. Files under `SL-01/` belong to that slice. IDs such as `S-07` are unique across the product.

| Folder | Written by | Also read by |
| --- | --- | --- |
| `product/`, `design/` | Product and Design | Everyone |
| `tech/`, `src/`, `ops/` | Architecture and Development | Product and Design: `architecture.md`, `feasibility.json`. QA: `api-contract.yaml` only. Release: all except `src/` |
| `qa/` | QA | Development: defect reports and evidence only. Release: all |
| `release/` | Release and scripts | You, at Gate 4 |

The workflow script enforces this. It gives each run only its allowed files, and rejects a run that changed anything outside its own area.

### One ID chain from requirement to defect

Every item names its parent. That lets a script, not an agent, find a requirement with no test or a task with no requirement.

| Item | Example ID | Points to |
| --- | --- | --- |
| Requirement | `R-04` | Goal in the brief |
| Story | `S-07` | `R-04` |
| Acceptance criterion | `S-07.2` | `S-07` |
| Screen | `SC-03` | `S-07` |
| Task | `T-012` | `S-07.2`, `SC-03` |
| Test case | `TC-021` | `S-07.2` |
| Defect | `D-005` | `TC-021`, `S-07.2`, commit |

### States of an item

| State | Paths | Moves on when |
| --- | --- | --- |
| `defining` | Small, Full | Requirements pass their checks and you approve Gate 1 |
| `designing` | Full | Feasibility is done, screens are saved, checks pass and you approve Gate 2 |
| `planning` | Small, Full | Full: plan checks pass, `cases.json` exists and you approve Gate 3. Small: only `cases.json` is needed |
| `building` | All | Every task is merged and checks pass; on Full, `security.json` passes too |
| `testing` | All | QA’s tests have run, no must-have has a gap and no high-severity defect is open |
| `fixing` | All | Every defect sent back is resolved, then back to `testing` |
| `reviewing` | All | The frozen commit passes everything, the final review says ready (Full only) and you approve Gate 4 |
| `releasing` | All | The build from int is on prod and its smoke test passes |
| `watching` | All | The watch period ends. If a rollback limit is crossed first, the release is undone, this item becomes blocked and a new item opens |
| `released` | All | End state |
| `blocked` | All | A limit was hit, and you decide |

Smaller open defects do not stop an item, but Gate 4 lists them.

**On a Small item,** a script writes a one-task `plan.json` after Gate 1. There is no separate requirements check, so Gate 1 and the QA run that writes the cases do that job: QA reports any criterion it cannot test. If the item needs a new screen, make it in Claude Design before Gate 1.

**On a Fix,** intake saves the expected behaviour as the single criterion in `stories.json`. Before the build, a script turns it into a one-task `plan.json` and a one-case `cases.json`, tested through the API or browser. The builder reproduces the bug with a failing test, and QA checks the case without seeing the code.

### Where progress is recorded

Each item has one small state file, such as `SL-01.json`, on a separate Git branch that only the workflow script writes. It holds the path, state, approvals with file fingerprints, current commit, rounds used, and the model, result and cost of every run. GitHub issues and labels show a copy for people. Changing a label does not change the state, except `paused`, which the script treats as a request to stop.

### Branches

- `main` is protected. Only you merge into it, and only at gates. Gates 1 to 3 change documents only.
- `slice/SL-01` is created when building can start. Task pull requests merge into it automatically when checks and review pass, and int deploys from it.
- Gate 4 is the pull request from `slice/SL-01` to `main`. Merging it is the only action that promotes a new build to prod.
- On Full, `cases.json` travels in the Gate 3 pull request. On Small and Fix, planning files go onto the slice branch and reach `main` at Gate 4.

### One story traced through the files

Example product: an invoicing tool for freelancers.

1. `requirements.md` holds R-04: a freelancer can send an invoice by email. `stories.json` holds S-07 with criterion S-07.2: given an invalid client email, when I press Send, then nothing is sent and the field shows an error.
2. `feasibility.json` notes that there is no email service yet. `screens/` holds SC-03, including the error state.
3. `cases.json` holds TC-021 for S-07.2, level API and browser, written before any code. `api-contract.yaml` fixes the error response.
4. `plan.json` holds T-012: validate the address on the server and show the error, reusing the existing form field. The builder writes unit tests for invalid formats, then the code.
5. QA runs TC-021. The error shows, but the email was still queued. `report-1.json` records D-005, type `implementation`, with a screenshot and the response.
6. A new build run gets D-005, T-012 and the affected files only.
7. QA runs its full set again and it passes. The complete run on the frozen commit passes in every browser, the final review finds no gap, and Gate 4 opens.
8. After release, the failed-email rate stays under its limit for the watch period.

## Running it around the clock

“24/7” here means work starts whenever something is ready, day or night. One workflow script, called the dispatcher, reacts to events and starts one run. Between events nothing runs and no tokens are spent.

### What the workflow script does

It is ordinary code. No model decides what happens next, whether a file exists or whether a test passed.

| Part | Job |
| --- | --- |
| Route | Read the state file, pick the next run, count rounds and retries |
| Policy | Apply the risk rules, required gates, permissions, model and budget |
| Context | Give the run its task, IDs, file paths and output schema. It can look up more within its allowed files |
| Run | Start one agent with turn, dollar and time limits |
| Record | Check the output, save files and evidence, update the state file and cost |

Start with these as five functions in one script. Split them into separate services only when several repositories or teams need them.

### Surviving failures

- **Repeated events do nothing.** Each run is identified by its item, job and input fingerprints. If a good result for the same inputs exists, the script reuses it.
- **Interrupted runs start again.** Files are saved only after they pass their checks, so a crash leaves the last good state.
- **One event at a time per item.** Use one GitHub [concurrency group](https://docs.github.com/en/actions/how-tos/write-workflows/choose-when-workflows-run/control-workflow-concurrency) per item with `queue: max`. The default setting keeps only the newest waiting event and drops the others. The group covers only the short job that updates state and picks the next run. Agents run in separate jobs, so tasks that touch different files can be built at the same time.
- **Nothing gets stuck unnoticed.** An hourly script, with no tokens, finds items whose run died, retries once, then marks them `blocked`.

### Where to run it

| Option | Use it for | Limits to know |
| --- | --- | --- |
| Your terminal | The first slice, started by hand | Stops when the laptop sleeps |
| GitHub Actions, recommended | The real workflow | Uses Actions minutes as well as tokens or subscription usage |
| [Claude Code scheduled tasks](https://code.claude.com/docs/en/routines) | Simple recurring jobs, such as a weekly dependency check | Research preview; schedules run at most hourly |
| [Codex automations](https://learn.chatgpt.com/docs/automations?surface=app) | The same, on Codex | Tasks that need local files require the computer on and the app running |

### Two GitHub traps

- **Agents cannot trigger each other by default.** Most events created with the built-in `GITHUB_TOKEN` [do not start another workflow](https://docs.github.com/en/actions/how-tos/write-workflows/choose-when-workflows-run/trigger-a-workflow). `workflow_dispatch` and `repository_dispatch` do, so the dispatcher uses those. Open pull requests with a GitHub App token, or their checks wait for manual approval.
- **The built-in deploy approval button may not be available.** Required reviewers on a private repository [are not included in the Free, Pro or Team plans](https://docs.github.com/en/actions/reference/workflows-and-actions/deployments-and-environments). Gate 4 is therefore a release pull request, and merging it starts the deploy.

### Example: one QA test run

This is the pattern for every unattended role. Only the prompt, schema, tools and limits change.

```bash
claude -p "$(cat prompts/qa-test.md)" \
  --model sonnet \
  --setting-sources project \
  --strict-mcp-config --mcp-config .mcp.json \
  --permission-mode dontAsk \
  --allowedTools "Read,Write,Edit,Agent,Bash(npx playwright *),mcp__playwright-test__*" \
  --max-turns 80 --max-budget-usd 3 \
  --no-session-persistence \
  --output-format json --json-schema "$(cat schemas/qa-report.json)" \
  > run.json

jq -e '.is_error == false and .structured_output != null' run.json \
  && jq '.structured_output' run.json > qa/SL-01/report-1.json
```

`npx playwright init-agents --loop=claude` creates the `.mcp.json` browser server and the generator agent, so the clean folder must include both. The generator expects a Markdown plan, which the dispatcher writes from `cases.json`. The time limit is the GitHub job’s `timeout-minutes`, because Claude Code has no flag for it.

The isolation flags, limits, structured output and `jq` check ran correctly here with a one-line prompt. The browser part has not been tested yet.

`--setting-sources project` leaves out the plugins and hooks installed on your own account. To give a role one skill pack, add `--plugin-dir` with a pinned copy. Avoid `--bare` if you use a Claude subscription, because it [needs an API key](https://code.claude.com/docs/en/headless).

On Codex the equivalent is [`codex exec`](https://learn.chatgpt.com/docs/non-interactive-mode) with `--sandbox read-only` for reviewers or `workspace-write` for builders, plus `--ephemeral`, `--output-schema` and `-o`. Check the output file against its schema in both tools; do not rely on the exit code alone.

### Safety rules for unattended runs

- No agent holds prod credentials. Only the deploy script does, and only after Gate 4.
- No agent can merge a gate. The dispatcher commits the files, and protected branches require your approval.
- Treat issue text, web pages and user feedback as untrusted. Agents that read them get no secrets and no deploy tools.
- Use an allow list of tools. Use `bypassPermissions` only inside a disposable container.
- The label `paused` stops that item. Disabling the GitHub workflow stops everything.

## Token budget

The aim is the lowest total cost at the required quality. A cheap run that ships a defect, or has to be repeated, is not a saving.

### Pick the cheapest model that does the job reliably

| Model | Price per million tokens, in / out | Use it for |
| --- | --- | --- |
| None, a script | $0 | Routing, ID and file checks, formatting, tests, scans, reports, deploys |
| Haiku 5.5 | $0.10 / $0.50 | File searches, documentation updates, small text or settings changes |
| Sonnet 5.6 | $2 / $10 | Requirements, design briefs, features, debugging, refactoring, tests, routine reviews |
| Opus 5.6 | $4 / $20 | Architecture, security analysis, the final review, hard bugs |

Prices are from Anthropic’s [pricing page](https://platform.claude.com/docs/en/about-claude/pricing). Haiku costs five times more once a prompt passes 100,000 tokens, which is still well below Sonnet.

- **The plan sets the builder’s model.** Each task is marked simple, normal or hard, which means Haiku, Sonnet or Opus. The plan check confirms the marks. On the shorter paths there is no plan run, so the script marks text and settings changes simple and everything else normal. Sensitive areas are never marked simple.
- **Move up one model only after a failure.** A result gets two rounds on its assigned model. If it still fails its checks, it gets one last try on the next model up, with the failure attached. After that the item is blocked. A crash or a problem on int is not a reason to move up.
- **Move down with evidence.** If a kind of run passes first time on ten items, try the cheaper model and compare the defects.
- **Pin file searches to Haiku.** Claude Code’s search helper uses the same model as the run that starts it, so an Opus run also searches on Opus. A project agent named `Explore` with `model: haiku` [replaces it](https://code.claude.com/docs/en/sub-agents).

### Rules

1. **Scripts first.** Pay for a reviewer only after formatter, linter, types, tests and scanners pass.
2. **One job, one run.** A run may produce several related files, then it ends with a short result.
3. **Look up, do not copy.** Pass task IDs and file paths, never conversation history or a whole architecture document.
4. **One skill pack per agent.**
5. **Do not repeat finished work.** If the input fingerprints have not changed, reuse the last good result.
6. **Investigate only failures.** Scripts run the tests; the agent reads what failed.
7. **Cap everything.** Two rounds for any review plus one on the next model up, three QA rounds per slice, one retry for a crashed run.

One local test supports rule 4. The same one-line request, at three turns each, processed these input tokens on Haiku:

| Setup | Input tokens |
| --- | --- |
| A full personal setup: many plugins, hooks, instructions, connected tools | about 126,900 |
| Isolated, with one skill pack (agent-skills) | about 71,600 |
| Isolated, no skill pack | about 63,600 |

The full setup doubled the input, while one pack added about 13%. Runs on GitHub start clean, but local runs need the isolation flags shown above.

### Starting limits per run

These are my starting values, not measured costs. Adjust them after the first slice.

| Runs | Model | Turn limit | Dollar limit |
| --- | --- | --- | --- |
| Architecture plan, final review | Opus | 60 | $5 |
| Security check | Opus | 40 | $3 |
| Product write, design brief, QA cases, QA test | Sonnet | 80 | $3 |
| Build | Set by the task: Haiku, Sonnet or Opus | 80 | $1, $3 or $5 |
| Requirements, design and plan checks, feasibility, code review | Sonnet | 25 | $1 |

| Path | Runs | Limits added up |
| --- | --- | --- |
| Fix | 3: build, code review, QA test | $7 |
| Small | 5: product write, QA cases, build, code review, QA test | $13 |
| Full, 8 normal tasks | 27 | $61 |

These totals assume Sonnet builds, no rework and one QA test run. A simple Fix on Haiku has a $5 total. For a Full slice, set the overall limit at $90 to leave room for fixes. The dollar limit is [an estimate that can overshoot](https://code.claude.com/docs/en/headless), so also set a spending cap in your account. Claude Design and the `/feature` conversation are extra.

On a Full slice, $32 of the $61 goes to building and reviewing code. Each task that can safely be marked simple lowers the total by $2.

### Measure what a feature really costs

Claude Code reports the cost of each run, and the script saves it in the state file. After each release, compare:

- **Cost:** dollars and tokens per run, per feature and per model
- **Rework:** retries, model step-ups, QA rounds and blocked items
- **People:** minutes spent per gate
- **Speed:** days from request to release
- **Quality:** defects found after release

Change limits, models or agents only when these numbers support it.

### What the evidence says

- Anthropic reported [$9 for a single agent and $200 for a full three-role harness](https://www.anthropic.com/engineering/harness-design-long-running-apps) on the same kind of task. More agents cost far more, so each one must earn its place.
- In a later $124.70 run from the same article, three QA rounds cost $10.39 in total, about 8%. Independent QA is cheap compared with building.
- Agent teams that talk to each other use [about 7 times the tokens](https://code.claude.com/docs/en/costs) of a standard session when teammates run in plan mode. This workflow does not use them.

The Anthropic figures are single experiments, not averages.

## What already exists, and what to reuse

Reuse existing skills inside the roles, and build only the thin layer that connects them. BMAD with its BMad Loop add-on comes closest to the whole workflow. Its documentation describes reviewing and verifying each story, but I did not find a tester who works only from the requirements and the running app.

**Try [BMad Loop](https://github.com/bmad-code-org/bmad-loop) before writing your own build stage.** It is ordinary code that starts a fresh agent per story, runs your tests, reviews in a separate session, limits retries and budget, and supports both Claude Code and Codex. The catch: it needs BMAD’s planning format, and it calls itself an early open beta with breaking changes expected.

### Use these

| Tool | Use it for | Licence |
| --- | --- | --- |
| [agent-skills](https://github.com/addyosmani/agent-skills) | Discovery interview, architecture, security, accessibility and performance checks | MIT |
| [Superpowers](https://github.com/obra/superpowers) | Planning and test-first building | MIT |
| [pm-skills](https://github.com/phuryn/pm-skills) | Research, requirements, stories, test scenarios | MIT |
| [impeccable](https://github.com/pbakaus/impeccable) | Optional design critique and polish after Claude Design. Not a required step | Apache-2.0 |
| [Playwright agents](https://playwright.dev/docs/test-agents) | Browser tests, on Claude Code and Codex | Apache-2.0 |
| [Semgrep](https://github.com/semgrep/semgrep), [Gitleaks](https://github.com/gitleaks/gitleaks) | Code and secret scanning without tokens | LGPL-2.1, MIT |
| [claude-code-action](https://github.com/anthropics/claude-code-action), [codex-action](https://github.com/openai/codex-action) | Running roles in GitHub Actions | MIT, Apache-2.0 |
| Claude Design | Creating every screen, in a session with you | Part of Claude plans |

### Considered and not chosen

| Tool | What it does well | Why not the base here |
| --- | --- | --- |
| [OpenSpec](https://github.com/Fission-AI/OpenSpec) | Light proposal, design and task files for each change | Best lightweight alternative. Consider it for changes after launch |
| [Spec Kit](https://github.com/github/spec-kit) | Specification, plan and task commands | Overlaps the Design and planning roles; adds a second file layout |
| [BMAD Method](https://github.com/bmad-code-org/BMAD-METHOD) | Broad method from idea to software, with add-on modules | Closest in scope, but you would adopt its whole method and file format. Its separate test module, TEA, was not evaluated |
| [Symphony](https://github.com/openai/symphony) | Runs a Codex agent for each tracker issue | Similar idea to the dispatcher. OpenAI calls it an engineering preview, so copy the idea, not the dependency |
| [codex-plugin-cc](https://github.com/openai/codex-plugin-cc) | Codex reviews from inside Claude Code | Useful later as a second reviewer |
| [claude-code-security-review](https://github.com/anthropics/claude-code-security-review) | Security review on pull requests | Its README says it is not hardened against prompt injection, so trusted pull requests only |
| [Product-Manager-Skills](https://github.com/deanpeters/Product-Manager-Skills) | Large product management set | CC BY-NC-SA licence: non-commercial, so avoid it for a SaaS |

This is a review of documentation and repositories, not a hands-on benchmark. All repositories in the first table had commits in December 2026, except pm-skills, last updated in November.

### Avoid stacking

Superpowers, agent-skills and similar packs all cover planning, testing or review. Loading them together gives an agent competing instructions and costs tokens in every run. Keep them for your own interactive work, and give each unattended role only the skill named in its table.

Skills that ask questions, such as `interview-me`, `brainstorming` and `grilling`, belong only in the sessions you join. In an unattended run nobody answers.

Plugins on your computer do not follow you to other machines. In GitHub Actions, list them in the action’s [`plugins` input](https://github.com/anthropics/claude-code-action/blob/main/docs/usage.md) or keep a pinned copy in the repository.

### What you still need to build

All of it ships inside the one `feature` plugin, in the order the rollout needs it.

1. Schemas and checklists for the handoff files.
2. Six agent definitions with 13 short run prompts, plus the Haiku `Explore` agent.
3. The checkers for IDs, coverage and change impact.
4. The `/feature` command: setup, path choice and status.
5. The workflow script and its GitHub workflow, minus the build stage if BMad Loop suits you.
6. Templates for the gate page, the blocked message and the release report.

## Rollout and risks

Prove one complete feature by hand before building the plugin or the script. Automation only repeats what the prompts and files already do, good or bad.

| Step | Do | Move on when |
| --- | --- | --- |
| 1. By hand | Build one small real feature on the Full path. Start each run yourself and pass only files. Include int and prod, a rollback rehearsal and one alert | It is live, QA’s findings have been checked by hand, and you have real cost and time numbers |
| 2. Smallest engine | `/feature`, the state file, schemas, one run at a time, approvals | One command takes a Fix from request to release |
| 3. Build and QA | GitHub Actions, reviews, defect routing, evidence. Try BMad Loop here first | A slice goes from Gate 3 to Gate 4 without your help |
| 4. Define and design | Product and Design runs, usability evidence, two builders at once | A request reaches Gate 2 with only your planned sessions |
| 5. Operations | Alerts that open items, gradual rollout, cost report | An incident opens an item by itself |

Add Codex as a second reviewer only if QA misses too much.

### Targets

| Measure | Target |
| --- | --- |
| Requirements with testable criteria | 100% |
| Must-have criteria with QA evidence | 100% |
| Changes on prod that skipped int or your approval | 0 |
| Critical security findings at release | 0 |
| Releases with a rehearsed rollback | 100% |
| Runs stopped by a budget limit | Below 5%, then lower |

The last one is not zero on purpose. A limit that is never reached may be set too high to protect you.

### Main risks

| Risk | Early sign | Response |
| --- | --- | --- |
| Agents build the wrong product well | You approve Gate 1 in under a minute | Talk to users before Gate 1 |
| QA passes broken work | You find a bug by hand that was marked passed | Add the case to QA’s prompt as an example |
| Gates become rubber stamps | You approve without opening the screens or report | Make slices smaller |
| Fix loops burn budget | The second QA round finds as many defects as the first | Stop at the limit; the plan or a requirement is probably wrong |
| A cheap model costs more in the end | Many step-ups or extra rounds for one kind of run | Move that kind of run up a model |
| The impact check misses something | The frozen-commit run fails on an item marked unaffected | Add the missing link to the ID chain |
| Code ignores existing patterns | Reviews keep finding duplicate helpers or components | Update `architecture.md` and name the reuse in each task |
| Tools change | A skill or flag behaves differently after an update | Pin versions and update between slices |

### Still to confirm

- **Your GitHub plan.** Protected branches on private repositories [need GitHub Pro or Team](https://docs.github.com/en/get-started/learning-about-github/githubs-plans). On the Free plan, nothing technically blocks an unapproved merge.
- **Real cost per slice.** The limits here are starting values until the first run gives you numbers.

## Sources

All pages were opened on 29 December 2026.

- **Agent design:** [Harness design for long-running apps](https://www.anthropic.com/engineering/harness-design-long-running-apps), [Effective harnesses for long-running agents](https://www.anthropic.com/engineering/effective-harnesses-for-long-running-agents), [Multi-agent research system](https://www.anthropic.com/engineering/multi-agent-research-system)
- **Claude Code:** [headless mode](https://code.claude.com/docs/en/headless), [CLI reference](https://code.claude.com/docs/en/cli-reference), [subagents](https://code.claude.com/docs/en/sub-agents), [costs](https://code.claude.com/docs/en/costs), [permission modes](https://code.claude.com/docs/en/permission-modes), [GitHub Actions](https://code.claude.com/docs/en/github-actions), [scheduled tasks](https://code.claude.com/docs/en/routines), [plugins](https://code.claude.com/docs/en/discover-plugins)
- **Codex:** [non-interactive mode](https://learn.chatgpt.com/docs/non-interactive-mode), [GitHub Action](https://learn.chatgpt.com/docs/github-action), [skills](https://learn.chatgpt.com/docs/build-skills), [subagents](https://learn.chatgpt.com/docs/agent-configuration/subagents), [automations](https://learn.chatgpt.com/docs/automations?surface=app), [Symphony announcement](https://openai.com/index/open-source-codex-orchestration-symphony/)
- **GitHub:** [triggering workflows](https://docs.github.com/en/actions/how-tos/write-workflows/choose-when-workflows-run/trigger-a-workflow), [environments and reviewers](https://docs.github.com/en/actions/reference/workflows-and-actions/deployments-and-environments), [concurrency](https://docs.github.com/en/actions/how-tos/write-workflows/choose-when-workflows-run/control-workflow-concurrency)
- **Testing:** [Playwright test agents](https://playwright.dev/docs/test-agents), [tags](https://playwright.dev/docs/test-annotations), [browsers and devices](https://playwright.dev/docs/test-projects), [retries](https://playwright.dev/docs/test-retries), [reports](https://playwright.dev/docs/test-reporters), [accessibility testing](https://playwright.dev/docs/accessibility-testing)
- **Claude Design:** [help article](https://support.claude.com/en/articles/14604416-get-started-with-claude-design), [product page](https://claude.com/product/design), [artifacts in Claude Code](https://code.claude.com/docs/en/artifacts)

BMAD details come from its [unattended loop guide](https://docs.bmad-method.org/build/autonomous-development-loops/) and the BMad Loop README. Repository licences and activity dates come from GitHub and are linked in the tool tables.
