# Spec: `/feature` V2

Built 2026-12-29. Design: [ai-product-workflow.md](../../ai-product-workflow.md). This file records only where the build differs from it.

## Verified

| What | How |
| --- | --- |
| Three paths, approvals, round limits, rejected edits, int lock, rollback, incident | `tests/test_feature.py`, with a fake agent |
| Fix path from request to prod with real agents | One run on a throwaway local app, 2026-12-29, about $0.40 up to Gate 4 |

## Not verified

- Small and Full paths with real agents.
- The GitHub workflow, gate pull requests and `gh` calls. They need a repository with the workflow on its default branch.
- Claude Design sessions, Playwright browser tests, and health checks against a real monitoring tool.

## Differences from the design

| Design | Built | Why |
| --- | --- | --- |
| Separate state branch | `state.json` on the feature branch | One branch to read and protect |
| `product/`, `design/`, `tech/`, `qa/` folders | `docs/features/<id>/` | Cannot collide with an existing product |
| One pull request per task, `slice/` branches, parallel builders | One `feature/<id>` branch, one task at a time | Less machinery; add when a feature has enough independent tasks |
| Gate pull requests always | Chat approvals locally, pull requests when unattended | No GitHub needed to work at a desk |
| Schemas checked per file | Checks in the script | One place |
| Scanners (Semgrep, Gitleaks) | Add them to the project's `test` command | Projects differ |
| Cross-browser and nightly runs, traceability file, Haiku `Explore` agent, cost comparison report | Not built | No first run to base them on |

## Limits

- QA and Release run in a folder without source code and get no file rule for other folders. A shell command could still reach outside; this is not a sandbox.
- Unattended, the job that deploys also runs the project's tests on agent-written code, with deploy secrets in its environment.
- Gate merges count only from the logins in `owners`.
