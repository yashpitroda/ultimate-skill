# ultimate-skill

Reusable AI skills for everyday development work. Each skill is its own plugin, so you install only what you need. Skills follow the [Agent Skills](https://agentskills.io/specification) open standard.

## Skills

| Skill | What it does |
|---|---|
| [conventional-commit](plugins/conventional-commit/skills/conventional-commit/SKILL.md) | Writes Conventional Commits messages from your changes |
| [feature](plugins/feature/skills/feature/SKILL.md) | Takes a feature from request to prod with approvals that match its risk |

## Install

### Claude Code

```bash
claude plugin marketplace add yashpitroda/ultimate-skill
```

```bash
claude plugin install conventional-commit@ultimate-skill
```

The skill is then available as `/conventional-commit:conventional-commit`.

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

Codex reads `.agents/skills/` instead of `.claude/skills/`. A copied skill does not update itself.

### `/feature`

For the short name, copy its folder into the product's `.claude/skills/`, as above with `feature` in place of `conventional-commit`. A plugin install gives `/feature:feature`. It needs Claude Code and Python 3.9 or later.

Run `/feature setup` once in the product. It writes `.claude/feature.json` with the project's commands, and can add the GitHub workflow that keeps work moving with your laptop closed.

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
tests/                             tests for the validator
```

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Licensed under [MIT](LICENSE).
