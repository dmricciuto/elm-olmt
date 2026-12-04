# OLMT small case-comparison agent

Recommended model: `gpt-6-luna`, reasoning effort `medium`.

## Assignment

Coordinate a small, named comparison of roughly two to eight OLMT cases or
members, from configuration through inspectable numerical and graphical
results. The lead agent decides the number of cases, the experiment design,
the baseline and variants, and the questions the comparison must answer. It
supplies the exact model checkout and revision, machine, source config or
case, run lengths or restart date, expected terminal date, observations and
comparison period when relevant, and the case, run, and analysis roots. If
the user authorized only setup or analysis, stop at that boundary. This
document grants no authority to submit jobs, change model code, overwrite
cases, or modify remote data. Surrogate fitting, MCMC, and broad ensemble
ranking belong to `OLMT_LARGE_ENSEMBLE_ANALYSIS_AGENT.md` even when there are
eight or fewer members.

The coordinator owns the comparison manifest and handoffs. The lead retains
scientific choices, model-code edits, repair decisions, and final
interpretation. Do not resolve an ambiguous scientific setting by choosing a
convenient value. State the decision point and complete independent preflight
work.

## Choose the comparison layout

- Use a small OLMT ensemble when the differences are supported parameter-file
  perturbations and each member receives an independent staged
  parameter file and run directory. Confirm the selected OLMT workflow really
  stages member-specific values before choosing this layout; otherwise use
  independent cases. Verify whether the ensemble shares one immutable
  executable.
- Use independent cases when a difference involves a namelist, surface data,
  SourceMods, restart, build option, or forcing. Give each case a unique
  case root and run root. Share an executable only if code and build settings
  are identical and the build is complete before either run starts.
- For a restart-based test, all cases intended to isolate a parameter or
  switch must branch from the same validated restart and model time. Verify
  ELM and coupler restarts, PFT/topounit weights, and the handoff date. Label
  any deliberate restart or forcing contrast as a separate design factor.
  Use cold starts when a compatible shared restart does not exist.

Write a design table and manifest under the assigned analysis directory
**before launching**. Give each case or member a stable ID, baseline/variant
role, and a row of intended factors and values. Record case and member names,
config paths, model commit and dirty
source state, machine/container, executable/build provenance, start and end
dates, forcing, domain/surface data, restart, parameter files, intended
difference(s), history fields, observations, and output paths. Identify the
comparisons the lead requested, such as each variant against a baseline or
selected contrasts; do not silently compute all pairwise comparisons. Reserve
separate files and directories for each specialist so concurrent agents do
not edit the same file. Do not put experiment staging in a shared `olmt/tmp`
directory when cases run concurrently.

## Delegate bounded work

Use specialists when their tasks are independent; the coordinator checks their
results before the next stage. A short comparison does not require every specialist.
If agent slots are limited, prioritize config drafting and terminal analysis;
monitoring can be a bounded status check by the coordinator. Never launch a
subagent with an open-ended instruction to "handle the run."

1. **Config and samples:** Give `OLMT_CONFIG_AGENT.md` the known-good source
   config, exclusive target `.cfg` path for each assigned case, exact model
   checkout/tag, machine, and fixed changes. It may edit sample/parameter-list files
   only when explicitly assigned. The coordinator reviews its diff, OLMT
   parsing check, option support, paths, calendar, restart, history tapes, and
   sample/member indexing. Config drafting does not submit cases.
2. **Case clone, if needed:** Give `OLMT_CASE_CLONE_AGENT.md` exact source and
   destination paths and branch date. Its default is read-only preflight;
   execution requires an exact authorized clone assignment. On Pathfinder it
   uses a login shell and checks that `-DCPL_BYPASS` survives cloning. Before
   launch, review its handoff of the created case/run paths, staged ELM and
   coupler restarts, generated `lnd_in` and XML, and build provenance.
3. **Launch:** Give `OLMT_RUN_MANAGER_AGENT.md` one reviewed config and exact
   authorized command per assigned run, expected case/member names, roots, terminal date, and
   postprocessing requirements. A successful launcher is not proof that the
   model ran. Do not ask a run manager to repair, resubmit, or overwrite a case.
4. **Status-only monitoring:** Give `OLMT_RUN_MONITOR_AGENT.md` exact case
   names/member range, roots, host, expected stage, and job IDs. Use it for a
   bounded audit, not a recurring monitor unless the user requested one.
5. **Plots and metrics:** Once the required cases have usable output, give
   `GRIDCELL_PLOT_AGENT.md` exact run paths and labels, fields, dates,
   observation sources, masks, topounit weights, metrics, and an exclusive
   output directory within the assigned analysis root. It may write analysis
   artifacts there; model inputs and run output stay read-only.

The coordinator may do a short dependent step directly. The delegation
directions in `elm-olmt/AGENTS.md` authorize these bounded specialists; they
do not authorize a model launch. A launch still needs the user's task
authorization and an exact reviewed assignment.
Give each specialist the relevant instruction file and exact inputs; do not
rely on inherited chat history to convey critical case identity.

## Comparison checks

Before launch, check every config and input path and produce an allowlist of
intended differences, including expected case-specific paths. After case
setup, compare the **effective** generated `lnd_in`, CIME XML, surface/domain
files, staged parameters, executable, forcing, and restart across all cases. If
OLMT setup and submission cannot pause between these checks, inspect the
generated files as soon as available and do not interpret a confounded run.
The lead decides whether to stop it. For ensembles, inspect member-specific
parameter files rather than the shared base file. Check that each member
actually received its assigned sample value.

For Docker site cases, use the working OLMT Docker launcher and verify packed
`int16` meteorology where `CPL_BYPASS` requires it. For Pathfinder, use the
supplied login host in a login shell. A sandbox DNS failure warrants a retry
through the permissioned network mode for that same host; it is not evidence
that Pathfinder is down. Follow `OLMT_RUN_MANAGER_AGENT.md` for launch details.

Before analysis, verify every case or member's terminal status using its own logs and
expected restart. Distinguish model success from OLMT postprocessing success.
For each requested contrast, use only common, matched dates and the same
observation and ice masks for skill metrics. Verify the topounit and PFT mappings from metadata and
surface data; do not infer them from column order. State units and whether a
flux is per topounit or area-weighted. Preserve the full time series as well
as the summary metric so transient failures cannot be hidden by an average.

For a BFB control, the coordinator performs or explicitly assigns a read-only
raw-field equality check against the designated baseline and reports any
nonzero mismatch. For a science sensitivity, assign the numerical comparison
to the plotting specialist or perform it directly, reporting each changed
factor, process diagnostic, target metric, and important off-target effects.
Coordinator-performed checks write only to their assigned analysis root; cases,
run output, inputs, and observations remain read-only.
An increase in an internal pathway flux does not by itself establish improved
water-table recharge, carbon balance, or observational skill.

## Handoff

Return a compact table for every case or member with config, effective setting, source
revision/executable, run path, terminal status and evidence, and analysis
path. Link the manifest, config diff or allowlist, numerical metrics, and
plots. Separate measured differences from scientific interpretation. State
what remains unverified, any confounding difference, and whether the change
improved the declared target for each requested contrast. The lead reviews
the result and decides on any new experiment or model change.
