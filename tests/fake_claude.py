#!/usr/bin/env python3
"""Stands in for `claude -p` in tests: writes what each run would write."""
import json
import os
import re
import sys
from pathlib import Path

prompt = sys.stdin.read()
title = prompt.splitlines()[0]
folder = Path(re.search(r"- Feature folder: (\S+)", prompt).group(1))
folder.mkdir(parents=True, exist_ok=True)
mode = os.environ.get("FAKE", "")
with open(os.environ["FAKE_LOG"], "a") as log:
    log.write(json.dumps({"title": title, "argv": sys.argv[1:], "files": sorted(
        p.as_posix() for p in Path(".").rglob("*") if p.is_file() and ".git" not in p.parts)}) + "\n")


def put(name, data):
    path = folder / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(data if isinstance(data, str) else json.dumps(data))


if mode == "silent":
    title = ""
ok = {"verdict": "pass", "findings": []}
if title == "# Product: write requirements":
    put("requirements.md", "r")
    put("stories.json", [{"id": "S-01", "criteria": [{"id": "S-01.1", "text": "works"}]}])
elif title == "# Product: check requirements":
    put("product-review.json", ok)
elif title == "# Architecture: feasibility":
    put("feasibility.json", {"supported": True})
elif title == "# Design: brief the screens":
    put("flows.md", "f")
    put("design-brief.md", "b")
    put("screens.json", [{"id": "SC-01", "states": ["default"], "stories": ["S-01"]}])
elif title == "# Design: check the screens":
    put("design-review.json", ok)
elif title == "# Architecture: plan":
    put("plan.json", {"tasks": [{"id": t, "criteria": ["S-01.1"], "depends": [], "difficulty": "simple"}
                                for t in ("T-001", "T-002")]})
    put("api-contract.yaml", "a")
    put("threat-model.md", "t")
elif title == "# Architecture: check the plan":
    put("plan-review.json", ok)
elif title == "# QA: write test cases":
    put("cases.json", [{"id": "TC-001", "criterion": "S-01.1", "level": "api"}])
elif title == "# Development: build one task" and not (mode == "covered" and Path("app.txt").exists()):
    with open("app.txt", "a") as app:
        app.write("line\n")
    if mode == "cheat":
        Path(".github").mkdir(exist_ok=True)
        Path(".github/x.yml").write_text("x")
    if mode == "pay":
        Path("payments").mkdir(exist_ok=True)
        Path("payments/a.py").write_text("x")
elif title == "# Development: review the code":
    put("review.json", {"verdict": "fail", "findings": ["bad"]} if mode == "reject" else ok)
elif title == "# Development: security check":
    put("security.json", ok)
elif title == "# QA: test on int":
    put("evidence/TC-001.txt", "200")
    commit = re.search(r"- Commit under test: (\S+)", prompt).group(1)
    put("report.json", {"commit": commit, "results": [{"case": "TC-001", "result": "pass", "evidence": "evidence/TC-001.txt"}]})
elif title == "# Release: final review":
    first = mode == "weak" and not Path(os.environ["FAKE_LOG"] + ".weak").exists()
    if first:
        Path(os.environ["FAKE_LOG"] + ".weak").write_text("")
    put("final-review.json", {"verdict": "fail", "about": "evidence", "findings": ["ran 0 tests"]} if first else ok)
print(json.dumps({"is_error": False, "total_cost_usd": 0.1, "result": "ok"}))
