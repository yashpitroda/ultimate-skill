# Architecture: check the plan

A separate run.

- **Read:** the requirements, `plan.json`, `api-contract.yaml`, `threat-model.md`, the code it names.
- **Judge:** fit with the existing architecture, task size, missing reuse, security gaps, unsafe data migration, wrong difficulty marks.
- **Write:** `plan-review.json`: `{"verdict":"pass"|"fail","findings":["T-001: ..."]}`.
