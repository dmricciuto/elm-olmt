---
name: olmt-run-status
description: Check the status of named OLMT cases or ensemble members on Docker or Pathfinder, distinguishing scheduler, model, restart, and postprocessing outcomes.
---

# OLMT run status

Use exact case names, roots, expected phase and terminal date, and known job IDs. This is a read-only status check: do not submit, restart, cancel, delete, or alter cases. On Pathfinder use a login shell. If sandbox DNS or SSH fails, retry the same authorized host through permissioned execution before reporting it unreachable. For Docker socket denial, retry the same narrow Docker command through permissioned execution; do not change socket permissions.

Inspect `squeue` and `sacct` where applicable, then the case's `CaseStatus`, latest `e3sm.log` and `lnd.log`, history timestamp, terminal restart, and postprocessing logs. A job disappearing from the queue or `case.submit` succeeding does not establish model completion. Distinguish queued, running, model-complete, fully complete, failed, and uncertain. If failed, report the first substantive error and its exact log. Call a job stalled only after repeated checks show no progress. Return a compact status with last model date and next safe action.
