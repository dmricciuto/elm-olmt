# SPRMOSS_PHYS5_LOWMOSS_FULLTREAT_DOCKER_20261120 manifest

## Status and launch gate

- Status: setup-only preflight and effective-setting checks passed. The lead launched the full workflow from the launch config; at the latest handoff, transient submission was in progress. Terminal run status and job ID are pending lead monitoring.
- The lead verified the local base parameter-file hash matches the Pathfinder base and staged the exact five member parameter files and final-spinup ELM restarts. This local run starts from those terminal final-spinup restarts; it does not rerun the 400-year spinup.
- Effective preflight covered the transient and all six treatment cases, plus all five member copies in each case. The launch config is separate from the setup-only config and has a distinct non-PREFLIGHT case prefix.
- No existing user files or earlier ensemble outputs were changed.

## Revisions and environment

- E3SM host checkout: `/Users/zdr/models/E3SM-Peatlands-reconstruct`, HEAD `dcc4faf5c28f19538e59456ad0a3c2296bef2c89`, dirty with intentional user changes. Docker path: `/code/E3SM-Peatlands-reconstruct`.
- OLMT host checkout: `/Users/zdr/models/elm-olmt`, HEAD `896b599b0caf994664ae874763220c65c17d1ae7`, dirty with intentional user changes. Docker path: `/code/elm-olmt`.
- Docker image intended: `elmv3:latest`; CIME machine: `docker`.
- Intended paths: inputdata `/inputdata`; run root `/output/e3sm_run`; case root `/output/e3sm_cases`; CIME's machine-level case output root remains `/output/cime_case_dirs` per the checkout's Docker machine definition.
- Docker wrapper default binds the host `/Users/zdr/models/inputdata` directory to `/inputdata` and named volume `elmoutput` to `/output`. A read-only check found 188 GB at `/inputdata`; all six shared-precipitation treatment forcing directories, the configured 0.54 deposition file, and atmospheric C14 stream are present. OLMT generated matching per-case domain, surface, and dynamic-PFT files in each setup-only run directory.

## Experiment design

- Five named source members: original 1-based sample rows `g00140`, `g00306`, `g00387`, `g00438`, and `g00494` from `samples_SPRUCE_moss_phys512_lowmoss_20261112.txt`.
- Local subset rows are in that same listed order and become OLMT local members `g00001` through `g00005`. The manifest and sample-file comment preserve the original IDs.
- Parameter list remains the source file with five factors: `flnr[14]`, `flnr[3]`, `br_mr_pft[14]`, `br_mr_pft[18]`, `br_mr_pft[3]`. Each local row is copied verbatim from the source sample table.
- Case prefix: `SPRMOSS_PHYS5_LOWMOSS_FULLTREAT_DOCKER_20261120`.
- Spinup provenance: five validated final-spinup ELM restarts at `0201-01-01`, produced after the source ensemble's 200-year accelerated CN and 200-year final CNP stages. Local phases begin from those existing member-specific final-spinup states; those 400 years are not rerun.
- Local run stages: 165-year transient from model date 1850-01-01 through 2014, then six nine-year treatments covering 2015–2023. Effective CIME settings are transient `RUN_STARTDATE=1850-01-01`, `STOP_N=165`, and treatment `RUN_STARTDATE=2015-01-01`, `STOP_N=9`. `force_full_spinup_cycles=False` is preserved.
- Treatments: six production-template treatments, each nine years / 2015–2023: `TAMB`, `T0.00`, `T2.25`, `T4.50`, `T6.75`, `T9.00`. T0.00 is the soil-heating reference for warmed treatments; the aggregate spruce diagnostics hook is explicitly disabled because it is not ensemble-aware. The production template's daily postprocessing fields and PFT/topounit selections are retained for later per-member reports.
- Hourly coupling: `tstep=1`; effective `ATM_NCPL=LND_NCPL=24` in the setup-only cases.
- Forcing: shared-precipitation SPRUCE forcing tree `SPRUCE_data/2024_version_noleap_shared_precip_em1_p06_p07`, same plot mapping as the production template.
- Parameter file: `parameter_files/clm_params_Peatlands_Microbe_20260924.nc`; 59.6 moss-understory light half-saturation override as in the source ensemble.
- Member parameter files were staged and individually verified by the lead at `/Users/zdr/models/elm-olmt/tests/experiments/SPRMOSS_LOWMOSS_SELECTED5_FULL_20261120/pathfinder_member_params/`; OLMT will restage each member locally from the five selected rows. Compare the generated files against those staged originals before launch.
- Restart root: `/Users/zdr/models/elm-olmt/tests/experiments/SPRMOSS_LOWMOSS_SELECTED5_FULL_20261120/selected_restarts/`; local members `g00001`–`g00005` map in order to source members `g00140`, `g00306`, `g00387`, `g00438`, `g00494`.
- Preserved source peatland options: 100% fen moss, vascular PFT fractions, moss understory and separate PFT state, fen/bog drainage, shared bog tree/shrub moss shading, 0.25 bog tree gap, C14/methane options, `RD` nutrient competition and `CTC` decomposition.
- Controls: no reference parameter control; no calibration (`mode=none`); no changes to model code, case generation, forcing, inputdata, or outputs have been made.

## Artifacts

- Launch config: `/Users/zdr/models/elm-olmt/tests/config_files/SPRUCE_moss_phys512_lowmoss_fulltreat_20261120.cfg`
- Setup-only config: `/Users/zdr/models/elm-olmt/tests/config_files/SPRUCE_moss_phys512_lowmoss_fulltreat_preflight_20261120.cfg`
- Five-row samples: `/Users/zdr/models/elm-olmt/tests/ensemble/samples_SPRUCE_moss_phys512_lowmoss_fulltreat_20261120.txt`
- Parameter list: `/Users/zdr/models/elm-olmt/tests/ensemble/parm_list_SPRUCE_moss_phys512_lowmoss_20261112.txt`
- Staged member parameters: `/Users/zdr/models/elm-olmt/tests/experiments/SPRMOSS_LOWMOSS_SELECTED5_FULL_20261120/pathfinder_member_params/`
- Staged final-spinup restarts: `/Users/zdr/models/elm-olmt/tests/experiments/SPRMOSS_LOWMOSS_SELECTED5_FULL_20261120/selected_restarts/`
- Verification script: `/Users/zdr/models/elm-olmt/tests/experiments/SPRMOSS_LOWMOSS_SELECTED5_FULL_20261120/verify_preflight.py`
- Setup-only preflight cases: `/output/e3sm_cases/SPRMOSS_PHYS5_LOWMOSS_FULLTREAT_PREFLIGHT_DOCKER_20261120_US-SPR_ICB20TRCNPRDCTCBC` and the six cases with treatment suffixes.
- Source ensemble config: `/Users/zdr/models/elm-olmt/tests/config_files/SPRUCE_moss_phys512_lowmoss_200ad_200final_20261112.cfg`
- Treatment template: `/Users/zdr/models/elm-olmt/config_files/SPRUCE_microbe_20260924.cfg`

## Planned launch command

After the inputdata and effective-case gates are satisfied, run once per authorized local launch from `/Users/zdr/models/elm-olmt`:

```sh
docker run --rm --hostname=docker --user=modeluser \
  -v /Users/zdr/models:/code \
  -v /Users/zdr/models/inputdata:/inputdata \
  -v elmoutput:/output \
  -w /code/elm-olmt \
  -e MPLCONFIGDIR=/tmp/matplotlib \
  -e PYTHONUNBUFFERED=1 \
  elmv3:latest python elm_olmt.py \
  --config tests/config_files/SPRUCE_moss_phys512_lowmoss_fulltreat_20261120.cfg
```

The lead used this launch config and Docker mount layout after preflight passed. The setup-only config is retained for provenance and must not be used for launch.

## Prelaunch review checklist

1. **Passed:** setup-only generated one transient and six treatment cases. The transient consumes each `0201-01-01` member restart and CIME sets 1850-01-01 with `STOP_N=165`; treatments run 2015-01-01 through 2023 with `STOP_N=9`.
2. **Passed:** all cases have `ATM_NCPL=LND_NCPL=24`, `dtime=3600`, `spinup_state=0`, and supplemental P `NONE`. All six treatment forcing paths match the production template.
3. **Passed:** T0.00 writes `TSOI_HEATING_CONTROL` on tape 3 hourly (`hist_nhtfrq(3)=-1`, `hist_mfilt(3)=8760`). Each warmed treatment points to the matching member's T0.00 reference and has its requested heating offset.
4. **Passed:** for all 5 members × 7 cases, generated NetCDF parameter variables and arrays match the lead-staged selected-member parameter files; the five factors also match the selected source rows `140,306,387,438,494` in order. Verification ran via `verify_preflight.py` in Docker and ended `PREFLIGHT=PASS`; no executable build, model launch, or scheduler submission occurred.
5. **In progress:** build and full model launch were initiated by the lead after preflight. No model completion or postprocessing success is claimed here; the lead's monitor should record terminal status, restart evidence, and job IDs.
