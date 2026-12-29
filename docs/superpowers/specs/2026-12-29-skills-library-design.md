# AI Skills Library: design

**Intent:** one public repo of reusable skills that other projects install one at a time, mainly in Claude Code and Codex.

**Goals:** independent skills, both tools from one `SKILL.md`, checked in CI, versioned per skill.
**Non-goals:** a custom installer, a docs site, a catalog of many skills.

## Approaches

| Approach | Trade-off |
|---|---|
| **One plugin per skill** (chosen) | Each skill installs and versions alone. A few small JSON files per skill. |
| One plugin holding all skills | Less boilerplate, but no individual install. |
| Bare `skills/` folders only | Simplest, but no plugin install or update path. |

## Decisions

- Manifests are hand-written; `scripts/validate.py` catches drift. Add a generator if editing them becomes a chore.
- Versions live in plugin manifests, never in marketplace entries.
- Only the open-standard frontmatter keys, so a skill works across tools.
- MIT license, one example skill.
