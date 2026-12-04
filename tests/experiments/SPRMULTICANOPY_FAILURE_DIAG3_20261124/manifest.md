# Paired-bog multicanopy failure diagnostic

## Purpose

Reproduce three distinct failures from the 512-member LOWMOSS APAR mapping
ensemble with an instrumented ELM executable. The experiment changes no
science settings or sampled parameter values. It adds diagnostic log output
at the vegetation-absorption closure guard and soil-energy abort, and requests
annual restarts.

## Member map

| Diagnostic member | Original member | Intended failure role | Expected timing |
|---|---:|---|---|
| `g00001` | 2 | Late low-vigor vegetation-mapping closure | about model year 75 |
| `g00002` | 393 | Asymmetric understory/microtopounit mapping closure | about model year 74 |
| `g00003` | 7 | Early high-vigor soil-energy balance | about model year 11 |

Parameter columns are, in order: shrub `flnr` (PFT 14), evergreen-tree
`flnr` (PFT 3), shrub `br_mr_pft`, moss `br_mr_pft` (PFT 18), and
evergreen-tree `br_mr_pft`.

| Diagnostic member | shrub flnr | evergreen flnr | shrub br_mr | moss br_mr | evergreen br_mr |
|---|---:|---:|---:|---:|---:|
| `g00001` | 0.0848541889 | 0.0725686775 | 3.8612391e-6 | 9.8853830e-7 | 6.0963292e-6 |
| `g00002` | 0.0520901297 | 0.1126787627 | 3.6257109e-6 | 9.7984078e-7 | 5.6495589e-6 |
| `g00003` | 0.1144336122 | 0.1264389354 | 2.8125379e-6 | 1.0928338e-6 | 2.3396409e-6 |

## Fixed experiment settings

- Site: US-SPR; paired hollow/hummock bog plus fen surface configuration.
- Stage: 100-year accelerated spinup, with CN during accelerated spinup.
- Timestep: hourly.
- Forcing: shared-precipitation plot-07 SPRUCE forcing.
- Microbe methane and aqueous configuration: inherited exactly from the
  source LOWMOSS APAR-mapping configuration.
- Multicanopy: enabled with 0.25 tree-gap fraction.
- Executable: one fresh, immutable build shared by the three members.
- Restart cadence: every model year.

## Intended-difference allowlist

Between members, only the five sampled parameter values in the table above
may differ. Relative to the source 512-member experiment, allowed changes are:

1. the three-row sample subset and new case/run names;
2. diagnostic-only log statements in `SurfaceRadiationMod.F90` and
   `BalanceCheckMod.F90`;
3. annual restart cadence; and
4. added annual diagnostic history fields.

All other effective namelist, parameter, surface/domain, forcing, build, and
physics settings must match the source experiment.

## Evidence to preserve

- Generated ensemble script showing `REST_OPTION=nyears`, `REST_N=1`.
- Member-specific parameter files and a row-to-member comparison.
- Earliest failing `e3sm.log` for every member.
- Last successful annual restart immediately preceding each failure.
- Closure targets, mapped absorption, residuals, denominators, topounit,
  radiation band, PFT identity, ELAI and ESAI printed before abort.
- For the soil-energy failure, patch/topounit/PFT identity, ELAI/ESAI,
  shortwave terms, closure diagnostic and component soil-energy terms.
