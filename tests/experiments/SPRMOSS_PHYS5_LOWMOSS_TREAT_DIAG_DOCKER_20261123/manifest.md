# SPRMOSS_PHYS5_LOWMOSS_TREAT_DIAG_DOCKER_20261123

## Objective and launch design

Replace the superseded local treatment chain with five nonensemble treatment-only workflows. Each starts directly from its own completed transient restart at `2015-01-01`; no accelerated spinup, final spinup, or transient phase is rerun. Each member runs the six production SPRUCE treatments (`TAMB`, `T0.00`, `T2.25`, `T4.50`, `T6.75`, `T9.00`) for nine years, ending at the `2024-01-01` boundary (calendar years 2015–2023). Hourly coupling (`tstep=1`, `ATM_NCPL=LND_NCPL=24`) and the existing met mapping, deep soil heating, T0.00 reference, parameter values, chemistry, and model options are retained.

There is no `[ensemble]` section or sample/parameter-list input in any launch config. OLMT therefore takes the nonensemble `case.submit` path and does not construct or invoke `manage_ensemble.py`; calibration mode remains `none`. The existing per-case daily diagnostic postprocessing remains enabled, with the requested missing variables added to the daily PFT/column tape. Existing profiles and C14 variables remain listed.

## Member mapping and source inputs

| Local case member | Source Pathfinder sample | Transient restart |
|---|---:|---|
| g00001 | g00140 | `/output/e3sm_run/UQ/ensembles/SPRMOSS_PHYS5_LOWMOSS_FULLTREAT_DOCKER_20261120_US-SPR_ICB20TRCNPRDCTCBC/g00001/SPRMOSS_PHYS5_LOWMOSS_FULLTREAT_DOCKER_20261120_US-SPR_ICB20TRCNPRDCTCBC.elm.r.2015-01-01-00000.nc` |
| g00002 | g00306 | same old prefix, member `g00002`, restart date `2015-01-01` |
| g00003 | g00387 | same old prefix, member `g00003`, restart date `2015-01-01` |
| g00004 | g00438 | same old prefix, member `g00004`, restart date `2015-01-01` |
| g00005 | g00494 | same old prefix, member `g00005`, restart date `2015-01-01` |

Each config uses the matching staged member parameter file from `/code/elm-olmt/tests/experiments/SPRMOSS_LOWMOSS_SELECTED5_FULL_20261120/pathfinder_member_params/` and preserves `moss_understory_light_half_saturation=59.6`. Source sample rows and the original five parameter files are retained read-only.

## Checkouts and environment

- OLMT: `/Users/zdr/models/elm-olmt`, HEAD `896b599b0caf994664ae874763220c65c17d1ae7`, dirty (pre-existing user changes; 39 tracked modified paths and numerous untracked inputs/configs/results at inspection). No model-code edits made for this experiment.
- E3SM: `/Users/zdr/models/E3SM-Peatlands-reconstruct`, HEAD `dcc4faf5c28f19538e59456ad0a3c2296bef2c89`, dirty (pre-existing user changes; 71 tracked modified paths). No model-code edits made for this experiment.
- Docker image: `elmv3:latest` (ARM), launch wrapper mounts `/Users/zdr/models:/code`, `/Users/zdr/models/inputdata:/inputdata`, and persistent volume `elmoutput:/output`; machine `docker`.
- `CPL_BYPASS` is required for this machine. The machine's CMake post-process rule adds `-DCPL_BYPASS`; confirm the built smoke executable's compile settings before production launch.
- Existing output trees are preserved. New preflight cases use the unique `...TREAT_DIAG_PREFLIGHT...` prefix; smoke uses a unique `...TREAT_DIAG_SMOKE...` prefix; production uses the requested `SPRMOSS_PHYS5_LOWMOSS_TREAT_DIAG_DOCKER_20261123` prefix.

## Diagnostics

The original diagnostics list is retained, including vertical-profile fields (`*_vr`) and C14 fields. The following missing requested fields are added to the daily history request with patch/PFT or column indexing selected from the ELM history declarations: `TLAI`, `ELAI`, `GPP`, `NPP`, `AR`, `MR`, `GR`, `XR`, `LEAF_MR`, `FROOT_MR`, `MOSS_NFIX_TO_NPOOL`, `FPG`, `FPG_P`, `H2O_MOSS_WC`, `H2O_MOSS_INTER`, `H2O_MOSS_STORAGE`, `MOSS_WATER_POTENTIAL`, `QFLX_MOSS_SOIL`, `QFLX_MOSS_ATM`, `QFLX_MOSS_RAIN`, `QFLX_MOSS_EVAP`, `MOSS_UNDERSTORY_FPSN`, `MOSS_UNDERSTORY_FPSN_COL`, `MOSS_UNDERSTORY_LEAF_MR`, `MOSS_UNDERSTORY_LEAF_MR_COL`, `MOSS_UNDERSTORY_PAR`, `MOSS_UNDERSTORY_PAR_LOCAL`, `MOSS_UNDERSTORY_PAR_TOP`, `MOSS_UNDERSTORY_PAR_DIRECT`, `MOSS_UNDERSTORY_PAR_DIFFUSE`, `ZWT`, `H2OSFC`, `SOILLIQ`, `SOILICE`, `TSOI`, `QVEGT`, `QSOIL`, and `BTRAN`.

The launch config leaves the existing daily grouping unchanged: one annual standard tape and a 365-record daily indexed tape (`hist_nhtfrq=-8760,-24`; `hist_mfilt=1,365`). A one-year `TAMB` smoke run for g00001 will verify the written NetCDF dimensions and variable presence before production launch.

## Configs and commands

- Launch configs: `configs/launch_g00001.cfg` through `configs/launch_g00005.cfg`.
- Setup-only preflight configs: `configs/preflight_g00001.cfg` through `configs/preflight_g00005.cfg`.
- Smoke config: `configs/smoke_g00001_TAMB_1yr.cfg`.
- Preflight command (run once per `g00001`–`g00005`): `python elm_olmt.py --config tests/experiments/SPRMOSS_PHYS5_LOWMOSS_TREAT_DIAG_DOCKER_20261123/configs/preflight_gNNNNN.cfg` inside the authorized Docker mount; setup-only mode.
- CIME preview command: from each generated preflight case directory, execute `/code/E3SM-Peatlands-reconstruct/cime/CIME/Tools/preview_namelists`.
- Smoke command: `python elm_olmt.py --config tests/experiments/SPRMOSS_PHYS5_LOWMOSS_TREAT_DIAG_DOCKER_20261123/configs/smoke_g00001_TAMB_1yr.cfg` inside Docker.
- Production launch command (one per member, after preflight and smoke gates): `python elm_olmt.py --config tests/experiments/SPRMOSS_PHYS5_LOWMOSS_TREAT_DIAG_DOCKER_20261123/configs/launch_gNNNNN.cfg` inside Docker.

## Status

- Preflight configuration parsing: PASS; all five preflight configs lack `[ensemble]` and set `treatment_only=True`.
- Setup-only case generation: PASS for all five members and six treatments.
- Restart mapping: each preflight case reports that its explicit 2015 restart already matches its generated domain.
- CIME `preview_namelists`: PASS for all 30 generated preflight cases. Effective namelists, staged parameters, treatment met streams/heating, and smoke history dimensions were reviewed.
- Smoke run: PASS. Production runs: launched, then interrupted by host storage/Docker failure; see the production status section below.

## Input hashes

Hash inventory is stored in `input_sha256.txt`; it covers all five selected member parameter files and all five 2015 transient restart files. Existing source run outputs and source files are read-only.

- Effective preflight check: 30/30 cases have the correct member-specific 2015 restart and staged parameter arrays. For TAMB/T0/T2.25/T4.50/T6.75/T9.00, forcing paths match plots 07/06/20/13/08/17 respectively. Heating offsets are 2.25/4.50/6.75/9.00, all warmed cases reference their own member's T0.00 `soil_temperature_reference.nc`, and T0.00 retains its hourly TSOI control tape. The ordinary daily tape stays `-24` with `mfilt=365`; h0 remains annual.
- Smoke run completed: `case.submit success`; terminal restart `2016-01-01`; daily h1 history has 365 time records and dimensions `pft=111`, `column=48`, `levgrnd=15`, `levdcmp=15`. All 38 requested fields are present with patch/PFT, column, soil-profile, or decomposition-profile dimensions as intended; representative `C14_*_vr` and `*_vr` profiles remain. Details are in `smoke_history_dimensions.tsv`.
- The smoke-built executable at `/output/e3sm_run/SPRMOSS_PHYS5_LOWMOSS_TREAT_DIAG_SMOKE_DOCKER_20261123/SPRMOSS_PHYS5_LOWMOSS_TREAT_DIAG_SMOKE_DOCKER_20261123_g00001_US-SPR_ICB20TRCNPRDCTCBC_TAMB/bld/e3sm.exe` has SHA-256 `e759ab5bf7bf0805b67daca9b8bc607a2ec4dcc05f9f079395dd6da036b24c10`; its CMake compile flags contain `-DCPL_BYPASS`. The five launch configs now point to this same verified `exeroot`; build options and source checkout are the same as smoke.
- Launch runner: `launch_members.sh` records a sequential reproducible command. Actual production launch used five separate Docker commands; g00002–g00005 were started concurrently for available resources. Each writes `production_gNNNNN.log`.

## Production status and storage interruption

- Production launch began after the preflight and smoke gates. Five independent Docker runs were started, one per member, sharing the smoke-verified executable and writing to unique member case/run paths.
- g00001: `TAMB` reached `case.submit success` and wrote the expected `2024-01-01` restart/history. OLMT advanced to T0.00; its terminal status is unverified because Docker Desktop stopped responding.
- g00002–g00005: the TAMB model submissions returned to OLMT, but each process stopped while creating the follow-on `case.postprocess` script with `OSError: [Errno 30] Read-only file system`. The exact CIME CaseStatus, restart, and history file inventories could not be rechecked after Docker Desktop became unavailable. No later treatments were launched for these members.
- Host capacity at failure: 926 GiB total, 889 GiB used, 2.7 GiB available (rounded display at 100%); Docker then reported `Docker Desktop is unable to start`. This is an external storage/service interruption, not a model-physics failure. Existing output trees were not deleted, pruned, or changed by this workflow. No further member work can resume until Docker is available with sufficient free capacity.
- Per-member logs: `production_g00001.log` through `production_g00005.log`. The g00002–g00005 logs retain their exact `case.postprocess` write errors.

## R2 restart under a fresh prefix

After Docker/storage recovery and user-approved cleanup of the superseded Nov 20 treatment outputs, the R2 workflow was launched under `SPRMOSS_PHYS5_LOWMOSS_TREAT_DIAG_R2_DOCKER_20261123`. The partial `...TREAT_DIAG_DOCKER_20261123` outputs remain untouched. R2 configs are `configs/launch_r2_g00001.cfg` through `launch_r2_g00005.cfg`; all point to the verified smoke executable and original member-matched 2015 restart/parameter inputs. Five independent Docker runs completed with exit code 0; logs are `production_R2_g00001.log` through `production_R2_g00005.log`. Each member completed TAMB, T0.00, T2.25, T4.50, T6.75, and T9.00.

- Final read-only audit: 30/30 treatment cases have `case.run success` and `case.submit success`, the terminal `2024-01-01` ELM restart, and a daily `2015-01-01` h1 history file. Each h1 file has 365 time records and dimensions `pft=111`, `column=48`, `levgrnd=15`, and `levdcmp=15`; all 38 requested diagnostic fields are present. Five additional C14 profile fields were also verified. All 168 h1 variables and dimensions in every production history file match the approved smoke history, confirming the standard diagnostics and history cadence were retained. Full case-by-case results are in `r2_final_audit.txt`.
- Docker containers were removed after their respective chains exited successfully. Host free space at R2 launch was 27 GiB and was 9.7 GiB after completion; the 5 GiB stop threshold was not reached. The old partial Nov 23 prefix and all base transient/restart outputs remain untouched.
