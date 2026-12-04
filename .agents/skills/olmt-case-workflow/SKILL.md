---
name: olmt-case-workflow
description: Execute and verify a user-authorized elm-olmt site run or a small controlled set of named cases, including dependent spinup, transient, and treatment phases on Docker or Pathfinder.
---

# OLMT case workflow

Start from the user's exact config, model checkout, inputdata, processor allocation, and requested cases. Before launch, record a manifest of source revision and dirty state, parameter and surface files, forcing, phase lengths, restart dates, physics options, executable identity, and expected outputs. Give each case its own case and run directory. A shared completed executable is fine when build options and source are identical.

Verify the generated CIME cases and effective `lnd_in` rather than trusting config names. For sequential phases, confirm the predecessor writes a restart on the exact required date. Keep dependent cases tied to their own predecessor; do not substitute another member's restart. On Pathfinder use a login shell and `case.submit` for dependencies. On Docker, retry a denied Docker socket through the execution tool's narrow permissioned command; do not change socket permissions.

Monitor `CaseStatus`, scheduler state when applicable, and the current run's driver and land logs. A submitted job or finished `case.submit` call is not proof of model completion. Require the expected final history and restart files, check that history tapes are nonempty and contain the requested fields, and separate model failure from postprocessing failure. Keep water, energy, carbon, and nutrient balance checks active unless the user explicitly authorizes a diagnostic bypass.

For two to eight named cases, hold unrequested inputs fixed and report the actual effective differences. Run independent cases on separate CPUs when this helps and resources allow. Stop at the user's requested phase; do not launch a full ensemble or treatments from a site-test request. Return run paths, status, last model date, logs, restart evidence, and any analysis artifacts.
