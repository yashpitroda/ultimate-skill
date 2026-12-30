#!/usr/bin/env python3
"""Stands in for `gh` in tests: pull requests live in a JSON file."""
import json
import os
import sys
from pathlib import Path

store = Path(os.environ["FAKE_PRS"])
prs = json.loads(store.read_text()) if store.exists() else {}
args = sys.argv[1:]
if args[:2] == ["pr", "create"]:
    url = "pr-{}".format(len(prs) + 1)
    prs[url] = {"head": args[args.index("--head") + 1], "state": "OPEN", "mergedBy": None, "comments": []}
    print(url)
elif args[:2] == ["pr", "view"]:
    print(json.dumps(prs[args[2]]))
elif args[:2] == ["pr", "close"]:
    prs[args[2]]["state"] = "CLOSED"
store.write_text(json.dumps(prs))
