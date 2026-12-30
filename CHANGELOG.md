# Changelog

Entries are grouped by plugin and version.

## feature 0.2.1 (unreleased)

- Fixed: files edited during a run could be lost, and switching branches during a run could overwrite the other branch. Discarded changes are now kept, and only one command runs per checkout.
- Fixed: a retry after int or prod now tests again and needs a new release approval.
- Fixed: an outage rolls back only the newest release, and no longer stops the unattended prod job.
- Fixed: work others pushed to `main` is now included and tested before a chat-mode release.
- Fixed: defects on the Fix and Small paths always reach the builder; output with a wrong structure is retried instead of crashing; tasks must be listed after the ones they depend on.
- Fixed: a task already covered by an earlier one goes to review instead of blocking the feature.
- Fixed: weak test evidence goes back to QA instead of the builder.
- Fixed: code and security reviews no longer fail because int evidence does not exist yet.
- Added: the `qa_tools` setting lists extra tools QA may use, for command-line and library products.
- Changed: Gate 4 lists the changed files. Copy `feature.yml` again: waiting incident reports are no longer replaced.

## feature 0.2.0 (unreleased)

- A workflow engine script decides every step; the six agents run with empty contexts.
- Fix, Small and Full paths with 1, 2 and 4 approvals, chosen by risk.
- Claude Design step, unattended GitHub Actions mode, health checks with rollback after release.
- Changed: state and file names differ from 0.1.0, so finish 0.1.0 features before updating.

## feature 0.1.0 (unreleased)

- First version: one path, two approvals, separate runs for cases, build, review and testing on int.

## conventional-commit 0.1.0 (unreleased)

- First version.
