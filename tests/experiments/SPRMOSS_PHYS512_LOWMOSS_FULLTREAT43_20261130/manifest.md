# SPRMOSS low-moss full-treatment 43-member workflow

## Status

Production workflow launched on Pathfinder after the methane regression passed. Final-spinup ensemble job 1387004 completed successfully for all 43 members. Transient job 1387008 is running; the six treatment jobs are submitted and dependency-pending.

## Design

Use all 43 successful bog-mean screen candidates from the Pathfinder AD ensemble. The source audit and exact member/parameter mapping are preserved in `/Users/zdr/models/elm-olmt/analysis_output/SPRMOSS_PHYS512_LOWMOSS_FULLTREAT43_20261130/manifest.md`. Local member `g00001`–`g00043` maps in order to source sample rows and source members `g00007`, `g00008`, `g00020`, `g00021`, `g00029`, `g00038`, `g00040`, `g00046`, `g00052`, `g00076`, `g00113`, `g00120`, `g00162`, `g00182`, `g00196`, `g00218`, `g00219`, `g00250`, `g00253`, `g00264`, `g00265`, `g00298`, `g00301`, `g00325`, `g00326`, `g00328`, `g00341`, `g00343`, `g00345`, `g00350`, `g00366`, `g00367`, `g00372`, `g00378`, `g00384`, `g00398`, `g00410`, `g00435`, `g00444`, `g00465`, `g00467`, `g00479`, `g00501`.

Keep the topounit caveat: none of these 43 meet the four-PFT-alive criterion in both hollow and hummock; the full audit found zero.

Phases: reuse source accelerated-CN restart at 0101-01-01; run 100-year final CNP spinup to 0201-01-01; run the 165-year transient (1850 to 2015); then TAMB, T0.00, T2.25, T4.50, T6.75, T9.00 for 2015–2023 (end date 2024-01-01). `tstep=1`; retain RD nutrient competition, CTC decomposition, paired bog multicanopy, moss understory, and production history fields. T0.00 remains the per-member reference for warmed-treatment hourly soil-heating control. The production config preserves all daily history/postprocessing fields and T0.00 hourly controller output. The aggregate diagnostic hook is disabled per the lead decision; ensemble-aware PDFs will be generated after all members and treatments complete.

## Config and sample files

- [Setup-only config](configs/setup_only.cfg): unique PREFLIGHT prefix; diagnostics hook disabled until treatment outputs exist.
- [Production config](configs/production.cfg): approved production prefix; aggregate diagnostics hook disabled per the lead decision.
- [43-row sample matrix](samples_SPRMOSS_LOWMOSS_CH4FIX_FULL43_20261130.txt): exact selected values from original sample rows, in the original five-parameter order.
- [Restart alias map](restart_alias_map.tsv): local OLMT member to source member, exact parameter file, and exact 0101 restart path.
- `stage_restart_aliases.py`: safe remote script that creates only new alias directories and symlinks; it refuses an existing alias root and never copies, overwrites, or deletes files. It has not been run.

Both configs use the exact requested Pathfinder patch checkout `/projects/hpcl-cli185/proj-shared/zdr/experiments/SPRMULTICANOPY_CH4FREEZEFIX_20261130/E3SM-Peatlands-Microbe`, `nsamples=43`, `np_ensemble=43`, `multi_treatment=True`, and `use_paired_bog_multicanopy=.true.`. Neither config uses obsolete shared-shading namelist names.

## Restart mapping

OLMT's `finidat_root` code resolves `root/gNNNNN` using local ensemble numbering and searches recursively for the latest restart. The alias root was staged before setup. All 43 aliases resolve to the mapped source members' 0101 restarts. The generated final-spinup member namelists now confirm that every member uses its mapped restart.

## Ensemble diagnostics plan

The lead directed that both configs disable the aggregate diagnostics hook. Current diagnostic readers expect flat case directories such as `<runroot>/<case>_T0.00/run`; the ensemble manager puts members under `<runroot>/UQ/ensembles/<case>/gNNNNN`. All requested production history/postprocessing fields and hourly T0.00 controller output remain configured. Ensemble-aware reports will be generated after all members and treatments complete. No model or diagnostics code was edited.

## Preflight results

Both configs parsed and setup-only generated all eight effective CIME cases without building or submitting. The generated final-spinup namelist has CNP and `spinup_state=0`; all cases have `dtime=3600`, `ATM_NCPL=24`, and `LND_NCPL=$ATM_NCPL` (24). Stop lengths are 100 years final spinup, 165 years transient, and 9 years per treatment. All six forcing directories and the configured ndep, C14, and parameter files exist. T0.00 writes `TSOI_HEATING_CONTROL` hourly on tape 3 (`hist_nhtfrq(3)=-1`, `hist_mfilt(3)=8760`). Each warmed case refers to T0.00; ensemble-copy rewrites the reference to the corresponding member file. The production paths were absent before the production launch.

The 43-row sample matrix was compared with the mapped source parameter NetCDF files: all five parameter values matched for all members. After launch, all 43 final-spinup member `lnd_in` files were checked: each finidat resolves to its mapped source restart, each member parameter file matches its selected sample row, `spinup_state=0`, and `dtime=3600`. At the last log sweep, all 43 members had `lnd.log.*` files and no fatal, abort, NaN, segmentation, or MPI-abort markers were present. Member g00001 advanced hourly through 0002-04-20 14:00. PIO PNETCDF-open warnings fell back successfully to NETCDF.

## Production launch record — 2026-11-30 20:52 UTC

Launch used `pflogin.ornl.gov` in the Pathfinder `OLMT_pf` environment:

```sh
cd /projects/hpcl-cli185/proj-shared/zdr/elm-olmt
python elm_olmt.py --config tests/experiments/SPRMOSS_PHYS512_LOWMOSS_FULLTREAT43_20261130/configs/production.cfg
```

Production case paths are under `/scratch/hpcl-cli185/zdr/e3sm_cases/SPRMOSS_LOWMOSS_CH4FIX_FULL43_20261130_US-SPR_*`; run paths are under `/scratch/hpcl-cli185/zdr/e3sm_run/SPRMOSS_LOWMOSS_CH4FIX_FULL43_20261130_US-SPR_*`; ensemble member directories are under `/scratch/hpcl-cli185/zdr/e3sm_run/UQ/ensembles/<case>/gNNNNN`.

| Phase | Case suffix | Slurm job | State at last check |
|---|---|---:|---|
| Final CNP spinup | `ICB1850CNPRDCTCBC` | 1387004 | COMPLETED, 43/43 restarts |
| Transient | `ICB20TRCNPRDCTCBC` | 1387008 | RUNNING on `blc117` |
| TAMB | `ICB20TRCNPRDCTCBC_TAMB` | 1387012 | PENDING (Dependency) |
| T0.00 | `ICB20TRCNPRDCTCBC_T0.00` | 1387015 | PENDING (Dependency) |
| T2.25 | `ICB20TRCNPRDCTCBC_T2.25` | 1387017 | PENDING (Dependency) |
| T4.50 | `ICB20TRCNPRDCTCBC_T4.50` | 1387025 | PENDING (Dependency) |
| T6.75 | `ICB20TRCNPRDCTCBC_T6.75` | 1387048 | PENDING (Dependency) |
| T9.00 | `ICB20TRCNPRDCTCBC_T9.00` | 1387089 | PENDING (Dependency) |

Final-spinup job 1387004 started 2026-11-30 15:47:53 local time. Its work directory is `/scratch/hpcl-cli185/zdr/e3sm_cases/SPRMOSS_LOWMOSS_CH4FIX_FULL43_20261130_US-SPR_ICB1850CNPRDCTCBC`; its batch log is `/scratch/hpcl-cli185/zdr/e3sm_cases/SPRMOSS_LOWMOSS_CH4FIX_FULL43_20261130_US-SPR_ICB1850CNPRDCTCBC/run.SPRMOSS_LOWMOSS_CH4FIX_FULL43_20261130_US-SPR_ICB1850CNPRDCTCBC.1387004`.

Final spinup finished in 01:01:43 with all 43 terminal restarts and no fatal, NaN, methane, or balance-error markers. At the next live audit the transient had all 43 member logs advancing: dates ranged from 1937-12-16 to 1968-12-31, with a median date of 1947-08-03, and no fatal markers.

The shared executable is `/scratch/hpcl-cli185/zdr/e3sm_run/SPRCH4_FREEZEFIX_REG4_20261130_US-SPR_ICB1850CNRDCTCBC_ad_spinup/bld/e3sm.exe`, SHA-256 `ccf6dbb252403697da151a40d232ed06ef946c56af8ec48a4e3809b6c1c0055d`. The E3SM checkout revision is `dcc4faf5c28f19538e59456ad0a3c2296bef2c89` and was dirty before launch. The OLMT checkout is `896b599b0caf994664ae874763220c65c17d1ae7` and was also dirty before launch (`elm_olmt.py`, `model_ELM/ensemble.py`, `model_ELM/main.py`, and the parameter file had modifications). This run manager made no source, config, or scientific-setting changes.
