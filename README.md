# ultimate-skill

[![ci](https://github.com/yashpitroda/ultimate-skill/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/yashpitroda/ultimate-skill/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

Reusable AI skills for everyday development work. Each skill is its own plugin, so you install only what you need. Skills follow the [Agent Skills](https://agentskills.io/specification) open standard.

## Skills

| Skill | What it does | Works in | Status |
|---|---|---|---|
| [conventional-commit](plugins/conventional-commit/skills/conventional-commit/SKILL.md) | Writes Conventional Commits messages from your changes | Any tool that reads `SKILL.md` | Early (0.1) |
| [feature](plugins/feature/skills/feature/SKILL.md) | Takes a feature from request to prod, with approvals that match its risk | Claude Code | Experimental (0.2) |

> [!WARNING]
> `/feature` runs an agent with an unrestricted shell on your account, and it can deploy. Read [Safety](#safety) first, and try it on a throwaway project.

## Quick start

In Claude Code:

1. Add this repo as a plugin marketplace:

   ```bash
   claude plugin marketplace add yashpitroda/ultimate-skill
   ```

2. Install a skill:

   ```bash
   claude plugin install conventional-commit@ultimate-skill
   ```

3. Start a new session in a project with staged changes and type `/conventional-commit:conventional-commit`, or ask for a commit message.

You get a message like this. It commits only if you ask it to.

```
fix(auth): reject expired refresh tokens

The expiry check compared seconds with milliseconds, so tokens never expired.
```

## Other ways to install

### Codex

```bash
codex plugin marketplace add yashpitroda/ultimate-skill
```

Then install the plugin from the plugins list in the ChatGPT desktop app.

### Any tool that reads `SKILL.md`

Copy the skill folder into your project. From a clone of this repo:

```bash
mkdir -p /path/to/project/.claude/skills && cp -R plugins/conventional-commit/skills/conventional-commit /path/to/project/.claude/skills/
```

Codex reads `.agents/skills/` instead of `.claude/skills/`. A copied skill has a short name, such as `/conventional-commit`, but does not update itself.

## `/feature`

Six agents (Product, Design, Architecture, Development, QA and Release) do the work. A script decides every step, and nothing reaches prod through the workflow without your approval.

### Requirements

- Claude Code, git, and Python 3.9 or later
- macOS or Linux. On Windows, nothing stops two commands from running at once in the same checkout.
- Commands that test, deploy to `int` and `prod`, smoke-test and roll back your product, on both `int` and `prod`. Without them it builds and reviews, but does not release.
- One earlier deployment on `int`, because the rollback is rehearsed there before QA tests
- For unattended mode: GitHub Actions and the `gh` CLI

### Set up

1. Install it. This gives `/feature:feature`; for the short name `/feature` used below, copy the folder instead, as shown above.

   ```bash
   claude plugin install feature@ultimate-skill
   ```

2. In your product, run `/feature setup`. It reads the code and writes `.claude/feature.json`.
3. Review that file and commit it to `main`. The engine reads its settings only from there.

### Use

| Type | What happens |
|---|---|
| `/feature <request>` | Proposes a path, then starts when you agree |
| `/feature` | Lists the features in progress |
| `/feature <id>` | Continues one |
| `/feature <id> <change>` | Changes one, after telling you which approvals it will undo |

Risk decides the path. You can choose a longer one, never a shorter one.

| Path | For | You approve |
|---|---|---|
| Fix | A bug in existing behaviour | Release |
| Small | One task using existing APIs | Scope, release |
| Full | Anything larger, or touching a sensitive area such as sign-in, payments or personal data | Scope, design, plan, release |

After a release, a `health` command is checked for 24 hours (Fix) or 7 days. If it fails three times within about two minutes, the release is rolled back and an incident opens. By default the check runs only when you continue the feature, so do that daily, or use unattended mode.

### Settings

All settings are in `.claude/feature.json`. Start from [the example](plugins/feature/skills/feature/assets/feature.example.json).

| Setting | Meaning |
|---|---|
| `main` | Your main branch |
| `gates` | `chat` to approve in the conversation, `pr` to approve by merging pull requests in unattended mode |
| `owners` | GitHub logins whose merges count as approval |
| `commands` | `test`, `deploy_int`, `rollback_int`, `deploy_prod`, `smoke`, `rollback` and `health`. `rollback_int` restores the previous build on `int`; `rollback` does so on prod. |
| `int_url` | Address of the `int` environment that QA tests |
| `qa_tools` | Extra tools QA may use, such as `Bash(python3 *)` for a command-line product |
| `sensitive_paths` | File patterns that move a feature to the Full path. Add your own, such as `*billing*`. |
| `protected` | Files agents may not change, such as deploy scripts |
| `max_usd` | Spending limit per feature. The example sets 90, so lower it for a first try. |

Never put a secret in this file. Unattended mode reads secrets from GitHub: the Claude token from the repository, and deploy secrets from the `int` and `prod` environments.

### Safety

- **It is not a sandbox.** The build agent's prompt forbids deploying, but nothing technical stops it. Do not keep prod credentials where your account can read them.
- **Tests can read the Claude token.** They run code that an agent wrote.
- **Rollback does not revert `main`.** After a failed release, `main` still holds the change. Revert it before you release again.
- **Unattended mode does not notify you** when a feature is blocked. Check `/feature` or the Actions log.

### What has been tested

| Part | State |
|---|---|
| Engine rules: paths, approvals, retries, rollback | Automated tests with a fake agent |
| Fix path to prod with real agents | One run on a throwaway app |
| Full path with real agents | One run, stopped at the final review by its $6 limit. Never reached prod. |
| Small path with real agents, GitHub workflow, Claude Design step | Not yet run |

The [workflow design](docs/ai-product-workflow.md) explains the reasoning. The [V2 spec](docs/superpowers/specs/2026-12-29-feature-v2-design.md) lists what was built differently.

## Update or remove

```bash
claude plugin marketplace update ultimate-skill
```

```bash
claude plugin update conventional-commit@ultimate-skill
```

```bash
claude plugin uninstall conventional-commit@ultimate-skill
```

Restart Claude Code after an update. Changes are listed in [CHANGELOG.md](CHANGELOG.md).

## Troubleshooting

| Message | Fix |
|---|---|
| `.claude/feature.json is not committed on main` | Run `/feature setup`, then commit the file to `main` |
| `uncommitted changes; commit or stash them first` | Commit or stash your work, then start the feature again |
| `another feature command is running in this checkout` | Wait for it, or use a second checkout with `git worktree add` |
| `cannot release: no ... command` | Add the command to `.claude/feature.json` on `main`, then ask to retry |
| `Spent $..., over the $... limit` | Raise `max_usd` on `main`, push it if you have a remote, then ask to retry |

If an edit you made during a run is missing, look in `.git/feature-discarded/`.

For anything else, [open an issue](https://github.com/yashpitroda/ultimate-skill/issues).

## Layout

```
.claude-plugin/marketplace.json    catalog for Claude Code
.agents/plugins/marketplace.json   catalog for Codex
plugins/<name>/
  .claude-plugin/plugin.json       Claude manifest
  plugin.json                      portable manifest (Codex)
  skills/<name>/SKILL.md           the skill, written once
  evals/<case>/                    behavior tests
templates/skill/                   starting point for a new skill
scripts/validate.py                structure and consistency checks
tests/                             tests for the validator and the /feature engine
docs/                              workflow design and specs
```

## Contributing

[CONTRIBUTING.md](CONTRIBUTING.md) covers adding a skill, testing and releasing. Before you open a pull request, run:

```bash
python3 scripts/validate.py
```

```bash
python3 -m unittest discover -s tests
```

## License

[MIT](LICENSE)
