#!/usr/bin/env python3
"""Check every plugin and both marketplace files. Standard library only."""
import json
import re
import sys
from pathlib import Path

NAME = re.compile(r"[a-z0-9]+(-[a-z0-9]+)*")
SEMVER = re.compile(r"\d+\.\d+\.\d+(-[0-9A-Za-z.-]+)?")
# Agent Skills open standard. Other keys are rejected by some tools.
FRONTMATTER_KEYS = {"name", "description", "license", "compatibility", "metadata", "allowed-tools"}


def frontmatter(path):
    """Parse top-level `key: value` lines. Indented lines belong to `metadata`."""
    lines = path.read_text(encoding="utf-8").splitlines()
    if not lines or lines[0] != "---" or "---" not in lines[1:]:
        raise ValueError("missing --- frontmatter block")
    fields = {}
    for line in lines[1:lines.index("---", 1)]:
        if not line.strip() or line[0] in " #":
            continue
        key, sep, value = line.partition(":")
        value = value.strip()
        # Multi-line YAML would need a YAML library, so require one line.
        if not sep or value[:1] in ("|", ">"):
            raise ValueError("use one `key: value` per line: " + line)
        quote = value[:1] if value[:1] in ("\"", "'") else ""
        if quote:
            if len(value) < 2 or not value.endswith(quote):
                raise ValueError("unclosed quote: " + line)
        # Unquoted values like these are not valid YAML, so a tool may not load the skill.
        elif value.startswith(tuple("[{*&!%@`,]}")) or ": " in value or " #" in value or value.endswith(":"):
            raise ValueError("wrap the value in quotes: " + line)
        fields[key] = value[1:-1] if quote else value
    return fields


def check_skill(skill_dir):
    fields = frontmatter(skill_dir / "SKILL.md")
    errors = []
    name = fields.get("name", "")
    if name != skill_dir.name or len(name) > 64 or not NAME.fullmatch(name):
        errors.append("name must be kebab-case, at most 64 characters, and match the folder")
    if not 1 <= len(fields.get("description", "")) <= 1024:
        errors.append("description must be 1 to 1024 characters")
    unknown = sorted(set(fields) - FRONTMATTER_KEYS)
    if unknown:
        errors.append("non-standard frontmatter keys: " + ", ".join(unknown))
    return errors


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def check_plugin(plugin):
    errors = []
    claude = load(plugin / ".claude-plugin" / "plugin.json")
    portable = load(plugin / "plugin.json")
    for key in ("name", "version", "description"):
        if claude.get(key) != portable.get(key):
            errors.append("the two plugin.json files disagree on " + key)
    if claude.get("name") != plugin.name:
        errors.append("manifest name must match the folder")
    if not SEMVER.fullmatch(str(claude.get("version", ""))):
        errors.append("version must be semantic, such as 1.2.3")

    skills = sorted(p for p in (plugin / "skills").glob("*") if p.is_dir())
    if not skills:
        errors.append("no skills/<name>/ folder")
    for skill in skills:
        try:
            errors += [skill.name + ": " + e for e in check_skill(skill)]
        except (OSError, ValueError) as error:
            errors.append(skill.name + ": " + str(error))

    cases = [p.parent for p in plugin.glob("evals/*/prompt.md")]
    if not cases or not all(list(case.glob("graders/*.md")) for case in cases):
        errors.append("needs evals/<case>/prompt.md with at least one graders/*.md")
    return errors


def check_marketplace(path, plugins):
    errors = []
    listed = []
    for entry in load(path)["plugins"]:
        name, source = entry.get("name"), entry.get("source")
        listed.append(name)
        target = source.get("path") if isinstance(source, dict) else source
        if target != "./plugins/{}".format(name):
            errors.append("{}: source must be ./plugins/{}".format(name, name))
        if "version" in entry:
            errors.append("{}: set version in plugin.json only".format(name))
    if sorted(listed, key=str) != plugins:
        errors.append("lists {} but plugins/ holds {}".format(listed, plugins))
    return errors


def validate(root):
    errors = []
    plugins = sorted(p for p in (root / "plugins").glob("*") if p.is_dir())
    names = [p.name for p in plugins]
    checks = [(p, check_plugin, (p,)) for p in plugins]
    for marketplace in (".claude-plugin/marketplace.json", ".agents/plugins/marketplace.json"):
        checks.append((root / marketplace, check_marketplace, (root / marketplace, names)))
    for path, check, args in checks:
        where = path.relative_to(root).as_posix()
        try:
            errors += ["{}: {}".format(where, e) for e in check(*args)]
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
            errors.append("{}: cannot read: {!r}".format(where, error))
    return errors


if __name__ == "__main__":
    problems = validate(Path(__file__).resolve().parent.parent)
    for problem in problems:
        print(problem, file=sys.stderr)
    print("{} problem(s)".format(len(problems)))
    sys.exit(1 if problems else 0)
