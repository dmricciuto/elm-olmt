# SPRUCE LOWMOSS pair-fix 512-member AD100 rerun

## Purpose

Rerun the unchanged 512-row LOWMOSS physiology ensemble for 100 years of
accelerated CN spinup after correcting and validating paired-bog multicanopy
water and energy accounting. This is the ensemble-scale gate following the
successful targeted regressions for original members 2, 393, and 7 near model
years 75, 79, and 11.

## Immutable model provenance

- E3SM snapshot: `/projects/hpcl-cli185/proj-shared/zdr/experiments/SPRMULTICANOPY_PAIRFIX3_20261124/E3SM-Peatlands-Microbe`
- E3SM base commit: `dcc4faf5c28f19538e59456ad0a3c2296bef2c89`
- Reused executable: `/scratch/hpcl-cli185/zdr/e3sm_run/SPRMULTICANOPY_PAIRFIX3_20261124_US-SPR_ICB1850CNRDCTCBC_ad_spinup/bld/e3sm.exe`
- Executable SHA-256: `0564ba0e59bcc82cceb851a15a040101ce462146d64c5c004854620544aa37f7`
- OLMT root: `/projects/hpcl-cli185/proj-shared/zdr/elm-olmt`
- Inputdata: `/projects/hpcl-cli185/world-shared/e3sm/inputdata`

## Experiment design

- Production config: `tests/config_files/SPRUCE_moss_phys512_lowmoss_pairfix100ad_20261125.cfg`
- Preflight config: `tests/config_files/SPRUCE_moss_phys512_lowmoss_pairfix100ad_20261125_preflight.cfg`
- Parameter list: `tests/ensemble/parm_list_SPRUCE_moss_phys512_lowmoss_20261112.txt`
- Samples: `tests/ensemble/samples_SPRUCE_moss_phys512_lowmoss_20261112.txt`
- Members: 512 unchanged sample rows; five sampled parameters.
- Stage: 100-year accelerated-decomposition spinup only.
- Nutrients: CN during accelerated spinup; ten initial carbon-only years.
- Coupling: hourly CPL_BYPASS (`ATM_NCPL=LND_NCPL=24`).
- Resources: four exclusive PF nodes, 128 one-rank members per node.
- Forcing: shared-precipitation SPRUCE plot-07 forcing.
- Surface: paired hummock/hollow bog plus 100% fen moss.
- Multicanopy: enabled; tree gap fraction 0.25.

## Required preflight evidence

1. The generated accelerated-spinup namelist has `spinup_state=1`, CN mode,
   the paired-bog multicanopy switch, hourly coupling, and 100-year stop.
2. Member parameter files map sample rows 1, 2, 7, 393, and 512 exactly.
3. The batch script requests four PF nodes, 128 tasks per node, and 512 ranks.
4. The case reuses the recorded executable and does not rebuild.
5. No case, run directory, or active job already uses the production prefix.

## Completion criterion

All 512 member directories must contain the terminal
`0101-01-01-00000` ELM restart and no ELM/CIME balance or execution failure.
Record the Slurm job ID, launch time, terminal status, member completion count,
and any failures below.

## Launch record

- Setup-only preflight completed on Pathfinder on 2026-11-25.
- Effective ELM namelist: `spinup_state=1`, `suplnitro='NONE'`,
  `suplphos='ALL'`, `dtime=3600`, `hist_nhtfrq=-8760,-8760`,
  `hist_mfilt=100,100`, `use_paired_bog_multicanopy=.true.`, and
  `bog_tree_gap_fraction=0.25`.
- CIME XML: `STOP_OPTION=nyears`, `STOP_N=100`, `REST_OPTION=nyears`,
  `REST_N=100`, `ATM_NCPL=LND_NCPL=24`, and the recorded reusable EXEROOT.
- The preflight pickle contains the exact 512 by 5 sample matrix
  (`maximum absolute difference=0`) and PFT mapping `[14,3,14,18,3]`.
- Generated ensemble script requests four exclusive PF nodes, 128 tasks per
  node, 512 tasks total, and a 24-hour limit.
- Production Slurm job: `1375450`, submitted 2026-11-25.
- Initial scheduler state: `PENDING (Resources)` with `Features=PF`, four
  nodes, 512 tasks, and one CPU per task.
- Production case:
  `/scratch/hpcl-cli185/zdr/e3sm_cases/SPRMOSS_PHYS512_LOWMOSS_PAIRFIX100AD_20261125_US-SPR_ICB1850CNRDCTCBC_ad_spinup`.
- Production ensemble output:
  `/scratch/hpcl-cli185/zdr/e3sm_run/UQ/ensembles/SPRMOSS_PHYS512_LOWMOSS_PAIRFIX100AD_20261125_US-SPR_ICB1850CNRDCTCBC_ad_spinup`.

## Terminal audit (2026-11-30)

- Slurm reported wrapper job `1375450` as `COMPLETED` after 9 minutes 49
  seconds, but this is not model completion.
- All 512 expected member directories and both history-file headers exist.
- All 512 land logs terminate in `BalanceCheckMod.F90` line 580 at model
  step 496; zero members report successful model termination or write the
  terminal restart.
- Every `h0` and `h1` file has `time = 0`, so no annual NPP or TLAI value is
  available for ensemble analysis.
- The failure is common to all sampled parameter vectors and occurs in the
  standalone fen-moss column during a thin-snow state (`snl=0`,
  `frac_sno_eff=0.07894`). The water residual is approximately
  `-2.11e-4 mm` per hourly step.
- The diagnosed accounting error is in the new standalone-moss vapor
  reconciliation: its `snl=0` branch divides the area-weighted vapor flux by
  the exposed fraction, while `SoilHydrologyMod` treats `snl>=0` as no
  resolved snow and subtracts `qflx_evap_grnd` without applying that fraction.
  The resulting over-removal is exactly the observed residual to numerical
  precision.
- No PFT-level productivity or LAI ranking is scientifically valid from this
  run. The next gate is a corrected one-member cold-start smoke test through
  at least one complete year, followed by the three saved-year regressions,
  before another 512-member submission.
