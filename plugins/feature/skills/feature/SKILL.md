---
name: feature
description: Takes a feature in an existing product from request to prod with separate agents and approval gates. Use only when the user types /feature or explicitly asks to run the feature workflow. Not for bug questions, code review or ordinary coding requests.
license: MIT
compatibility: Needs Claude Code, git and Python 3.9 or later. Unattended mode also needs GitHub Actions and the gh CLI.
---

# Feature

You talk to the user. `scripts/feature.py` (next to this file) decides every step and runs each agent with an empty context. Never do an agent's work yourself, edit `state.json`, or approve for the user. Below, `F` means `python3 <this folder>/scripts/feature.py`.

| Type | Do |
| --- | --- |
| `/feature setup` | Setup, below |
| `/feature <request>` | Intake, below |
| `/feature` | `F status`, then ask which one to open |
| `/feature <id>` | `F drive <id>` |
| `/feature <id> <change>` | Say which approvals it will undo, confirm, then `F changes <id> "<change>"` |

## Setup

Once per product. Never overwrite a file; show the difference and ask.

1. Read the code. Write `docs/architecture.md`: modules, conventions, reusable components, APIs, how to run and test. For a UI product, record colours, type and components in `docs/DESIGN.md`. For a new product, interview the user and write `docs/brief.md`.
2. Copy `assets/feature.example.json` to `.claude/feature.json`. Fill commands from the project. Ask for any you cannot find; never invent one. `rollback` undoes prod and `rollback_int` undoes int; never give both the same target. Each must fail if the previous build is not running afterwards. int needs one earlier deployment, because the engine rehearses the rollback there before QA. Without int or either rollback, say that nothing will be released. Without `health`, say there is no monitoring. QA can use `curl` and Playwright; for a CLI or library, add what it may run to `qa_tools`, such as `Bash(python3 *)`.
3. Unattended (laptop closed): copy this whole folder to `.claude/skills/feature/` and `assets/feature.yml` to `.github/workflows/`, set `gates` to `pr` and `owners` to the user's GitHub login. List what the user must do: add the secrets, allow Actions to create pull requests, add setup and deploy steps to the workflow, protect `main`, create the `int` and `prod` environments for deploy secrets, and keep "Automatically delete head branches" off (a merged gate would delete the item's state).
4. Show the changes and ask before committing to `main`.

## Intake

1. Read the relevant code and project rules. Ask only what the code cannot answer.
2. Pick the size: `bug` (changes existing behaviour), `small` (one task, existing APIs), `large` (anything else). Name every sensitive area it touches: `auth`, `permissions`, `payments`, `personal-data`, `data-format`, `api`, `external-service`. When unsure, include it.
3. Tell the user the path, why, and its approvals: Fix 1, Small 2, Full 4. They may choose a longer path, never a shorter one. Wait for yes.
4. `F new "<request, including their answers>" --size <size> [--sensitive a,b] [--path full]`
5. With `gates: chat`, run `F drive <id>`. With `gates: pr`, push the `feature/<id>` branch; GitHub takes over and the user can close the window.

## Driving

`F drive <id>` can run for many minutes: start it in the background. It stops when it needs the user. Tell them not to edit files or switch branches in this checkout meanwhile; `git worktree add` gives them a second one. Changes a run throws away are kept in `.git/feature-discarded/`.

- **Gate:** show what it printed and the files it names. On yes, `F approve <id>`, then drive again. On a change, `F changes <id> "<their words>"`.
- **Screens:** Claude Design needs the user. Tell them: run `/design` with `docs/features/<id>/design-brief.md`, pick a direction, refine, export each screen and state to `screens/` as `SC-01-error.html` or `.png`, and update `docs/DESIGN.md`. For customer-facing work, record who tried the prototype in `usability.md`, or "skipped, because". Then `F screens-done <id>`. In unattended mode, committing and pushing the screens is enough.
- **Blocked:** show the problem and the choices. `F retry <id>` after they fix the cause. After int or prod it tests again and asks for the last approval again.
- **Release:** happens only after the last gate. After it, `F drive <id>` once a day checks health in chat mode. Chat mode merges into the local `main` only: offer to push it.

## The six agents

| Agent | Runs, each with its prompt in `references/` |
| --- | --- |
| Product | `product-write`, `product-check` |
| Design | `design-brief`, `design-check` |
| Architecture | `architecture-feasibility`, `architecture-plan`, `architecture-check` |
| Development | `development-build`, `development-review`, `development-security` |
| QA | `qa-cases`, `qa-test` |
| Release | `release-final-review` |

Whoever writes something never checks it. QA and Release run in a folder without the source code.
