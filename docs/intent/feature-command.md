# Intent: the `/feature` command, version one

Confirmed 2026-12-29.

- **Outcome:** one `/feature` command takes a feature from request to prod in one open session. It hands work between steps itself, and separate runs check the work.
- **User:** the author first, in an existing product. Others can install it, but they do not shape version one.
- **Why now:** the author is the glue today: picking skills, carrying context and chasing the next step.
- **Success:** one real medium-sized feature ships with one command and two approvals, without the author choosing a skill, moving context or finding a bug that was marked as passed.
- **Constraint:** the author's attention is the main limit, ahead of token cost. They are needed only for the opening questions, the two stops and real blockers.
- **Two stops:** before building (scope, screens and approach together), and before release (working feature on int, with evidence).
- **Changed 2026-12-29:** the user asked for unattended running, six agents, four approvals, three paths, Claude Design sessions and monitoring. See the V2 spec.
- **Out of scope for V1:** running with the laptop closed, the GitHub dispatcher, team ownership, new-product discovery, and polish for strangers.
- **Still open:** which product and feature goes first.
