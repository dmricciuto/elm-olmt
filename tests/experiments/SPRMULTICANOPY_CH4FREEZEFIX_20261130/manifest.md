# Frozen zero-capacity methane transport regression

## Purpose

Verify that a fully frozen saturated gas phase is treated as a closed,
transport-inactive control volume rather than converting its physical zero
capacity to machine tiny and overflowing the mobile O2 concentration.

## Source

- Local checkout: `/Users/zdr/models/E3SM-Peatlands-reconstruct`.
- Base commit: `dcc4faf5c28f19538e59456ad0a3c2296bef2c89` plus the existing validated
  multicanopy/thin-snow working changes.
- Pathfinder snapshot:
  `/projects/hpcl-cli185/proj-shared/zdr/experiments/SPRMULTICANOPY_CH4FREEZEFIX_20261130/E3SM-Peatlands-Microbe`.
- Intended new source differences are limited to
  `MicrobeGasTransportMod.F90`, `MicrobeMethaneMod.F90`, and their Phase-3
  oracle/tests.

## Tests

1. Phase-3 transport unit tests, including zero-capacity inventory retention
   and separation of mobile segments by a frozen layer.
2. A fresh Pathfinder build.
3. Four 17-year accelerated-CN runs using the exact parameter rows from
   original failed members `g00006`, `g00025`, `g00214`, and `g00362`.
   These cover the common saturated-O2 NaN, a broader state NaN, and a large
   finite transport residual. All balance checks remain active.

## Effective settings to verify

- Hourly CPL_BYPASS (`ATM_NCPL=LND_NCPL=24`).
- Accelerated spinup has `spinup_state=1` and CN nutrients.
- Shared SPRUCE precipitation forcing and unchanged PFT/topounit structure.
- Four sample rows map exactly to their source member parameter values.
- Success requires four terminal `0018-01-01` ELM restarts and no invalid
  methane transaction, NaN, or balance abort.

## Run record (2026-11-30)

- Setup-only preflight config: `tests/config_files/SPRUCE_ch4_frozen_capacity_regression4_20261130_PREFLIGHT.cfg` (exclusive `_PREFLIGHT` case prefix).
- Submitted config: `tests/config_files/SPRUCE_ch4_frozen_capacity_regression4_20261130.cfg`.
- Effective production case settings: `ATM_NCPL=24`, `LND_NCPL=24`, `spinup_state=1`, `use_cn=.true.`, and `do_budgets=.true.` in the generated `CaseDocs/lnd_in`; shared precipitation forcing and 22-PFT/three-topounit surface generation succeeded.
- Preflight case: `/scratch/hpcl-cli185/zdr/e3sm_cases/SPRCH4_FREEZEFIX_REG4_20261130_PREFLIGHT_US-SPR_ICB1850CNRDCTCBC_ad_spinup`.
- Production case: `/scratch/hpcl-cli185/zdr/e3sm_cases/SPRCH4_FREEZEFIX_REG4_20261130_US-SPR_ICB1850CNRDCTCBC_ad_spinup`.
- Shared executable/run build directory: `/scratch/hpcl-cli185/zdr/e3sm_run/SPRCH4_FREEZEFIX_REG4_20261130_US-SPR_ICB1850CNRDCTCBC_ad_spinup/bld`.
- Built executable: `e3sm.exe`, build snapshot `e3sm.exe.261130-150005`; SHA-256 `ccf6dbb252403697da151a40d232ed06ef946c56af8ec48a4e3809b6c1c0055d`.
- Build SLURM job `1386821`: `COMPLETED`, exit code `0`. Build provenance is in `bld/GIT_LOGS_HEAD.261130-150005`, `bld/GIT_STATUS.261130-150005`, and `bld/GIT_SUBMODULE_STATUS.261130-150005`. The model checkout HEAD was `dcc4faf5c28f19538e59456ad0a3c2296bef2c89`; `git status --short` was empty at launch.
- Aggregate OLMT ensemble SLURM job `1386829`, submitted once by `case.submit_ensemble`; four `e3sm.exe` job steps (`.0` through `.3`) were active at the last audit.
- Member run root: `/scratch/hpcl-cli185/zdr/e3sm_run/UQ/ensembles/SPRCH4_FREEZEFIX_REG4_20261130_US-SPR_ICB1850CNRDCTCBC_ad_spinup/{g00001,g00002,g00003,g00004}`.
- The saved OLMT case matrix has `nsamples=4`, `np_ensemble=4`; each generated `clm_params_0000N.nc` was read back. For members g00001–g00004 respectively, the parameter tuples `(flnr[14], flnr[3], br_mr_pft[14], br_mr_pft[18], br_mr_pft[3])` match all four source sample rows exactly (in their original row order).
- Latest observed history files at the last active audit were dated `0015-01-01` for g00001 and `0014-01-01` for g00002–g00004. No member error, abort, NaN, or invalid-methane-transaction line was found. Expected terminal `0018-01-01` restarts had not yet appeared; aggregate job remained running. Terminal evidence will be appended after monitoring completes.

## Terminal audit

- Aggregate ensemble job `1386829` ended `COMPLETED` with SLURM exit code `0`, but its model steps were mixed: steps `.0`, `.1`, and `.2` completed with exit code `0`; step `.3` failed with SLURM status `FAILED`, exit code `105:0`. The manager output `/scratch/hpcl-cli185/zdr/e3sm_cases/SPRCH4_FREEZEFIX_REG4_20261130_US-SPR_ICB1850CNRDCTCBC_ad_spinup/run.SPRCH4_FREEZEFIX_REG4_20261130_US-SPR_ICB1850CNRDCTCBC_ad_spinup.1386829` records `Ensemble member 4 failed to complete, skipping` and `1 ensemble members failed`.
- g00001, g00002, and g00003 are model-complete: each has `SPRCH4_FREEZEFIX_REG4_20261130_US-SPR_ICB1850CNRDCTCBC_ad_spinup.elm.r.0018-01-01-00000.nc`; their `lnd.log.261130-150609` logs record successful writing of the terminal ELM restart at nstep `148920`.
- g00004 failed on an active energy balance check. Earliest failure in `g00004/lnd.log.261130-150609`: timestep `0014-11-19_10:00:00`, nstep `121618`; `BalanceCheck: soil balance error (W/m2)`, `errsoi_col=-9700.7682993092985`, `errsoi_check=-6402.5070775441473`. `e3sm_log.txt` reports `PAIR_ENERGY_ABORT` at nstep `121618` and `ENDRUN:ERROR .../components/elm/src/biogeophys/BalanceCheckMod.F90 at line 957`, followed by `ERROR: Unknown error submitted to shr_abort_abort.` The paired-bog shared-overstory energy accumulator was active. No methane transaction, NaN, or CH4 transport error preceded the abort; no methane/NaN failure occurred in any member.
- Preserved failure and diagnostic evidence remains in `/scratch/hpcl-cli185/zdr/e3sm_run/UQ/ensembles/SPRCH4_FREEZEFIX_REG4_20261130_US-SPR_ICB1850CNRDCTCBC_ad_spinup/g00004/{lnd.log.261130-150609,e3sm_log.txt}`. The log contains the failing pair/column and patch soil-energy terms. The nearby daily history file `g00004/SPRCH4_FREEZEFIX_REG4_20261130_US-SPR_ICB1850CNRDCTCBC_ad_spinup.elm.h1.0014-01-01-00000.nc` exists but has zero time records after the abort; the prior complete daily history is `...elm.h1.0013-01-01-00000.nc`. No history record was flushed for the failure timestep.
- Overall regression classification: **failed / partial** (3 of 4 members reached terminal restart; g00004 failed before `0018-01-01`). Configured postprocessing was `variables=false`; no requested postprocessed NetCDF or diagnostic plots were part of this launch.
- No cancellation, restart, resubmission, source/config change, or balance-check change was made after the failure.
