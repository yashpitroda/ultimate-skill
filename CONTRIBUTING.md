# Contributing

## Add a skill

Use one kebab-case name (at most 64 characters) for the plugin folder, the skill folder and every `name` field. Names starting with `claude-` or `anthropic-` are rejected by Claude Code.

1. Copy `templates/skill/SKILL.template.md` to `plugins/<name>/skills/<name>/SKILL.md`.
2. Copy both `plugin.json` files from `plugins/conventional-commit/` and edit them.
3. Add an entry to both marketplace files.
4. Add `plugins/<name>/evals/<case>/prompt.md` with at least one file in `graders/`.
5. Add the skill to the table in `README.md`.

## Writing rules

- `description` decides when the skill runs. Say what it does, when to use it and when not to.
- Use only these frontmatter keys: `name`, `description`, `license`, `compatibility`, `metadata`, `allowed-tools`. Each takes one line, except `metadata`, a map with indented entries. Quote a value that contains `: ` or ` #`.
- Keep `SKILL.md` under 500 lines. Move detail to `references/`, code to `scripts/`, files to `assets/`, all inside the skill folder.
- A skill must not depend on another skill or on files outside its folder.
- Never put secrets, tokens or personal data in a skill.

## Test

Structure (also runs in CI):

```bash
python3 scripts/validate.py
```

```bash
python3 -m unittest discover -s tests
```

Claude Code's own checks, first for the marketplace, then for each plugin you changed:

```bash
claude plugin validate .
```

```bash
claude plugin validate plugins/<name>
```

Behavior. This calls the model and costs money, so it does not run in CI. `--no-publish` keeps the report on your machine:

```bash
claude plugin eval plugins/<name> --no-publish
```

A case that seeds a project (`feature` does) also needs `--scaffold`, which runs its script as you, and a tool grant:

```bash
claude plugin eval plugins/feature --no-publish --scaffold --allow-tools Bash Write Edit
```

## Version and release

Each plugin has its own [semantic version](https://semver.org), written in both `plugin.json` files:

- **Major:** the skill's behavior changes in a way users must adapt to.
- **Minor:** new capability.
- **Patch:** wording and fixes.

**Raise the version in every change that touches a plugin.** Installed copies stay on the old version otherwise.

To release, record the change in `CHANGELOG.md`, merge, then tag from a clean tree:

```bash
claude plugin tag plugins/<name> --push
```

## Retire a skill

Say it is deprecated at the start of its `description`, name the replacement, and release a minor version. Remove the plugin folder, both marketplace entries and the README row in a later release.
