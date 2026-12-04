# OLMT agent guidance

For repeatable work, use the task-specific `SKILL.md` files in
`.agents/skills/` first. They describe the procedure without requiring a
subagent. The matching `.claude/skills/` entries point to the same files for
Claude Code. The agent-role documents below are optional delegation guides;
the lead may perform a task directly using its skill. Keep scientific
decisions, code review, and interpretation with the lead.

All OLMT agents and their subagents may use Docker for authorized local work.
When the default sandbox cannot reach the Docker socket, retry the same
Docker command with the execution tool's permissioned mode
(`sandbox_permissions="require_escalated"` and a narrow Docker command prefix,
when available). A socket denial does not mean the container or output is
missing. Do not change socket permissions. If permissioned access is denied,
report that limitation to the lead, who can stage the needed files on the
host. Use the task's named container and mounts; do not guess paths or modify
unrelated containers.

For new SPRUCE OLMT tests, use an hourly model timestep (`tstep = 1` in
`[simulation]`, corresponding to 24 atmosphere and land coupling steps per
day) unless the user explicitly chooses another resolution. Verify the
effective `ATM_NCPL` and `LND_NCPL` in the generated case. If a water or
energy balance failure recurs, preserve the earliest failing log, model
date/time, and the relevant flux and storage history before changing the
timestep or disabling the check.

Accelerated decomposition spinup must use CN, including for experiments whose
final spinup and transient phases use CNP, RD, or CTC options. Do not infer
accelerated-spinup nutrient mode from the later phases or override OLMT's CN
default. Before launch, verify the effective accelerated-spinup namelist and
`spinup_state` separately from final spinup and transient settings.

Use `gpt-6-luna` for the OLMT agents in this directory. Here "light" means
the tool's `low` reasoning effort. Route the full workflow coordinator at
`high`; route config drafting, code scouting, and status monitoring at `low`;
route case cloning, run management, plotting, small-case comparison, and
large-ensemble analysis at `medium`. When specifying a model or effort for a
subagent, use `fork_turns="none"` and give it a self-contained assignment with
exact checkout, case paths, and task boundaries. The lead reviews scientific
choices and results. A harder science or model-code question stays with the
lead rather than silently upgrading a specialist to a more costly model.

For an authorized end-to-end OLMT workflow, use
`docs/OLMT_WORKFLOW_COORDINATOR_AGENT.md` with `gpt-6-luna` at `high`. It may
delegate the bounded stages below and is responsible for the manifest,
handoffs, completion evidence, and analysis artifacts. The lead decides the
experiment and owns final scientific interpretation.

When asked to generate or substantially modify an OLMT `.cfg`, use
`.agents/skills/olmt-config/SKILL.md`. For a bounded delegated draft, give a
smaller-model subagent an exclusive target file and the additional role
instructions in `docs/OLMT_CONFIG_AGENT.md`. If no suitable template exists
or the task requires science or workflow decisions, the lead decides those
first.

The lead agent must review the resulting diff and checks before accepting the
config. For config-drafting tasks it retains responsibility for scientific
choices and reporting results. It handles builds, remote changes, and job
submission unless it assigns an exact, user-authorized launch to a run
manager. Keep short, dependent, or overlapping-file edits with the lead agent.
These are workflow defaults, not permission to change model code, submit jobs,
or modify remote systems beyond the user's request.

For a bounded E3SM code-navigation question, the lead may assign a read-only
scout using `docs/OLMT_CODE_SCOUT_AGENT.md`. Use `gpt-6-luna` at low
reasoning effort for narrow symbol or call-path tracing. Supply the exact E3SM
checkout and commit, the case/config context, and one concrete question. The
lead reviews cited code paths and owns scientific interpretation and edits.

For a bounded status check of named OLMT cases or ensemble members, use the
read-only instructions in `docs/OLMT_RUN_MONITOR_AGENT.md` and normally assign
the audit to `gpt-6-luna` at low reasoning
effort). The lead agent handles interpretation and any repair or job control.
Do not create a recurring monitor unless the user asks for one.

For a user-authorized run, the lead may assign the exact config and launch
command to a run manager using `docs/OLMT_RUN_MANAGER_AGENT.md`. That agent
handles setup, build, submission, member-level monitoring, and standard
postprocessing for the assigned run. The lead retains scientific choices and
repairs. Status-only audits stay with the read-only run-monitor agent.

For a substantive case clone, use `docs/OLMT_CASE_CLONE_AGENT.md`. The clone
agent performs read-only preflight by default; it may create a clone only when
the lead agent supplies exact authorized source and destination paths. It must
use a login shell on Pathfinder. It never submits jobs or silently remaps a
restart; the lead agent handles those decisions.

For plotting and numerical comparison of named single-gridcell CIME runs,
use `docs/GRIDCELL_PLOT_AGENT.md`. Supply exact
run paths, requested variables and period, observation sources if any, and
the output location. The plotting agent keeps model inputs and runs read-only
and may create only the assigned plots, reusable analysis code, and metric
tables; the lead verifies scientific interpretation and any parameter
decision.

For an authorized small OLMT comparison of roughly two to eight named cases
or members that needs setup, execution, and analysis, use
`docs/OLMT_SMALL_CASE_COMPARISON_AGENT.md` as the coordinating workflow. The
lead decides the cases and contrasts. The coordinator may delegate exclusive
config, clone, run, monitor, and plotting tasks to the specialists above. The
lead supplies launch authority, reviews the effective case differences, and
owns the final interpretation. For a status-only or plot-only request, use
the narrower specialist directly.

For broad ensemble ranking, surrogate fitting, MCMC, or calibration analysis,
use `docs/OLMT_LARGE_ENSEMBLE_ANALYSIS_AGENT.md` even if there are eight or
fewer members. This role audits every member and its sample mapping before
fitting or ranking. It does not manage the ensemble run; give any authorized
launch to the run manager separately.
