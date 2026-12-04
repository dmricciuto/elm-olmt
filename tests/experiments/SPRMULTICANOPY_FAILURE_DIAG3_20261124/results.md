# Paired-bog multicanopy failure diagnostic results

## Run provenance

- Pathfinder build job: `1370061` (`COMPLETED`, exit 0).
- Diagnostic ensemble job: `1370069` (`COMPLETED`, exit 0 at the
  ensemble-manager level; all three selected members reproduced their model
  aborts).
- Executable SHA-256:
  `7ef2dd9fb2c823f3a448aa31a0fe9b67158888530b7996323d9ed108fd13c2ca`.
- Run root:
  `/scratch/hpcl-cli185/zdr/e3sm_run/UQ/ensembles/SPRMULTICANOPY_FAILURE_DIAG3_20261124_US-SPR_ICB1850CNRDCTCBC_ad_spinup`.
- The generated job used `REST_OPTION=nyears` and `REST_N=1`.

## Reproduced failures

| Diagnostic member | Original member | Failure | Model time | Last annual restart |
|---|---:|---|---|---|
| `g00001` | 2 | vegetation absorption mapping closure | `0075-03-21 14:00` | `0075-01-01` |
| `g00002` | 393 | vegetation absorption mapping closure | `0079-12-30 16:00` | `0079-01-01` |
| `g00003` | 7 | soil-energy balance | `0011-04-04 01:00` | `0011-01-01` |

Each checkpoint contains the ELM restart, ELM restart-history files, and the
coupler restart.

## Members 2 and 393: zero local donor for a pair-wide tree target

Both closure failures occurred in topounit 2, the lower bog unit (hollow;
surface elevation 465.00 m). Topounit 3 is the upper bog unit (hummock;
surface elevation 465.15 m).

At both failures, all three vascular host patches in the hollow had
`ELAI=ESAI=0`. Consequently their direct and diffuse tree denominators were
exactly zero. The shared paired-bog tree operator nevertheless produced a
positive absorption target because absorbing tree material remained in the
hummock. No hollow patch could receive the pair-wide tree absorption, so the
mapped hollow absorption remained zero and the strict closure guard aborted.

### Original member 2 (`g00001`)

- Direct/diffuse incident radiation: 33.3901 / 45.3885 W m-2.
- Tree absorption targets: 1.28177 / 0.707490 W m-2.
- Mapped absorption: 0 / 0 W m-2.
- Tree denominators: 0 / 0.
- Understory target and denominators: 0 / 0.
- The hummock retained deciduous-tree stem area (`ESAI=0.5`) and shrub
  foliage (`ELAI=1.809`, `ESAI=0.5`), even though evergreen-tree ELAI was
  zero.

### Original member 393 (`g00002`)

- Direct/diffuse incident radiation: 1.31564 / 5.23336 W m-2.
- Tree absorption targets: 0.340943 / 1.47109 W m-2.
- Mapped absorption: 0 / 0 W m-2.
- Tree denominators: 0 / 0.
- Understory target and denominators: 0 / 0.
- The hummock retained evergreen foliage (`ELAI=3.135`, `ESAI=0.5`),
  deciduous-tree stem area, and shrub foliage.

Thus member 393 did not expose a distinct understory-denominator failure. It
reproduced the same structural tree-mapping failure as member 2, under a
different surviving hummock canopy.

## Member 7: patch-to-column energy inconsistency

The paired-bog shortwave closure diagnostic was exactly zero on every printed
patch, so the failure was not missing solar energy. At the failing hollow
column, patch soil-energy residuals were large and compensating:

| Patch | Weight | ELAI | Patch soil residual (W m-2) |
|---|---:|---:|---:|
| evergreen tree | 0.48 | 11.491 | +20.6551 |
| deciduous tree | 0.186667 | 0 | -79.7469 |
| shrub | 0.333333 | 3.240 | +14.9324 |

Their weighted sum was +0.00582282 W m-2, which exceeded the unchanged
column soil-energy threshold of 1e-4 W m-2. The result is consistent with
mapping very different patch radiation/energy states onto patches that share
one soil column and storage update. It is not evidence for relaxing the
balance check.

## Recommended path

1. **Repair tree absorption at the physical pair scale.** Construct one
   paired-bog tree absorption budget and allocate it across all active tree
   donors in the hollow+hummock pair using pair-area weights and one pair-level
   denominator. Check tree closure over the pair. Keep the local understory
   layer and its closure topounit-specific. Do not assign absorbed tree energy
   to a zero-area foliage patch or silently delete the target.
2. **Separate shared overstory energy from local soil ownership.** The pair-
   scale tree layer needs a shared leaf-energy/atmospheric-flux solve (or an
   equivalent explicit pair-scale accumulator). Shading can remain local for
   each lower layer, but absorbed tree energy should not be forced through an
   arbitrary hollow or hummock soil column merely because that PFT owns the
   biological state.
3. **Use the saved restarts for two focused repairs.** Restart members 2 and
   393 from years 75 and 79 for a one-year tree-mapping test. Restart member 7
   from year 11 with iteration-residual diagnostics and the revised shared
   energy solve. Keep all existing closure thresholds.
4. **Add kernel tests before another ensemble.** Cover: one topounit with no
   tree donor; one with no vascular understory; both tree layers absent;
   stem-only deciduous trees; direct-zero/diffuse-positive radiation; and a
   high-LAI canopy sharing one soil column. Require pair/topounit radiation
   closure and column energy closure at the existing tolerances.
5. **Then rerun these three members for 100 years.** Only after all three pass
   should the 512-member screening ensemble be repeated.

As a temporary debugging aid, the pair-wide tree operator could be disabled
when either topounit has no local tree donor, but that introduces a state-
dependent discontinuity and removes physically plausible overhanging-tree
shading. It is not recommended as the scientific implementation.
