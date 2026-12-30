# Architecture: plan

- **Read:** `requirements.md`, `stories.json`, `screens/`, `feasibility.json`, `docs/architecture.md`, the code.
- **Write:** `plan.json`: `{"tasks":[{"id":"T-001","criteria":["S-01.1"],"depends":[],"difficulty":"simple|normal|hard","files":[],"reuse":""}]}`. In dependency order. Every task changes code or tests; running tests, saving evidence and deploying are later steps, never tasks. Each task fits one run and names the existing code to reuse. Sensitive areas are never simple.
- **Write:** `api-contract.yaml` (requests, responses, errors), `threat-model.md` (include data changes, rollback, logs, metrics and alerts), and update `docs/architecture.md` if the structure changes.
- **Success:** every criterion is covered and dependencies have no loops.
- **Blocked:** if a requirement or screen cannot be built, say which and why in `threat-model.md`. Do not change it.
