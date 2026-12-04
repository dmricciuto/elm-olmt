# US-Ivo ELM-Peatlands-Microbe comparison

Status: **default chain is active in CNP final spinup; the original four-topounit peat/JULES runs were stopped and superseded by corrected two-topounit replacements. The replacements are in CIME build/submission and have not yet reported `model execution starting` at the latest check.**

## Provenance and design

- E3SM checkout: `/Users/zdr/models/E3SM-Peatlands-Microbe` (symlink to `/Users/zdr/models/E3SM-Peatlands-reconstruct`), commit `dcc4faf5c28f19538e59456ad0a3c2296bef2c89`, intentionally dirty. Original tracked-diff SHA-256: `374d867960a9aa7ade9b8c779a8a134fbb66d1e08f6d84560a6ce7a93bfb6708`.
- OLMT checkout: `/Users/zdr/models/elm-olmt`, commit `896b599b0caf994664ae874763220c65c17d1ae7`, intentionally dirty. Original tracked-diff SHA-256: `f74c2dec505bdb00f50b55113fcb6089446937d2aaff8227fa900b9e2d148152`.
- Machine/image: local Docker, `elmv3`; inputdata is mounted through the experiment-local overlay described below. Output volume: Docker volume `elmoutput`; CIME roots inside it are `/output/e3sm_cases` and `/output/e3sm_run`.
- Parameter file for all cases: `/Users/zdr/models/elm-olmt/parameter_files/clm_params_Peatlands_Microbe_20260924.nc`, SHA-256 `480fcd116000ced8304f205dfc7a4202db3825d71c82b56d52c6d40c7e614a9d`. The four peat profile targets remain the selected file's provisional values: surface density 20 kg C m-3, deep density 90 kg C m-3, initial acrotelm 0.25 m, transition width 0.10 m.
- Each config sets final/transient biogeochemistry to CNP/RD/CTC with no supplemental P, hourly `tstep=1`, `nyears_ad=150`, `nyears_final=150`, `nyears_trans=157`, `trans_startyear=1850`, `force_full_spinup_cycles=True`, and postprocessing for 2004–2006. The 150-year spinup phases are exactly 50 cycles of the 3-year forcing. Per the user's correction, accelerated spinup is CN/RD/CTC with `spinup_state=1`; final spinup and transient are CNP/RD/CTC with `spinup_state=0`.
- Effective-file preflight was completed on setup-only cases. It confirmed `STOP_N=150/150/157`, transient `RUN_STARTDATE=1850-01-01`, `ATM_NCPL=24` and `LND_NCPL=$ATM_NCPL` (24), run-local parameter copies matching the expected SHA-256, and the staged bypass forcing. The default surface has one topounit and PFT 15=85%, PFT 13=15%. Corrected peat surfaces each have two topounits ordered hollow then hummock, fractional areas 0.43/0.57, elevations 568.0/568.2 m asl, bog flags 1/1, and peat depths 0.30/0.50 m; both topounits have PFT 19=85%, PFT 14=15%. Case 3 retains PFT 18 at 0% physical area and enables biological moss understory. The domain is 1×1 at 68.4865 N, 204.2497 E. The initial preflight audit is `preflight_configs/effective_case_audit.json`; corrected two-unit geometry/PFT audit is `preflight_configs/two_unit_surface_audit.json` from `preflight_configs/inspect_two_unit_surfaces.py`.
- The default chain uses prefix `USIVO_DEFAULT_ELM_LAUNCH_CNAD_20261117`. Corrected peat and JULES chains use fresh `*_TWO_UNIT_LAUNCH_CNAD_20261117` prefixes. The default config lets OLMT build the first executable in its AD case; both replacements point to that completed shared executable through `[machine] exeroot`.

## Cases and configs

| Case | Config | PFT cover | Options |
| --- | --- | --- | --- |
| Default ELM | `US-Ivo_default_elm.cfg` | PFT 15 85%, PFT 13 15% | HUMHOL, vertical transport, compaction, JULES, moss and peatland-root options off |
| Peat sedge/shrub | `US-Ivo_peat_sedge_shrub.cfg` | PFT 19 85%, PFT 14 15% | HUMHOL and peatland vertical transport on; no moss, JULES or compaction; default organic properties |
| JULES moss sedge/shrub | `US-Ivo_jules_moss_sedge_shrub.cfg` | Same vascular cover; PFT 18 at zero physical area | HUMHOL, vertical transport, compaction, JULES peat, prognostic moss water and moss understory on; peat depth 0.30 m |

The corrected peat configs use the code-supported `fluxnet_shuttle_peatlands` two-bog surface: hollow/inter-tussock fraction 0.43, hummock/tussock fraction 0.57, 0.20 m relief, 0.30 m hollow peat depth (the builder adds relief to hummock depth, producing 0.50 m), 1 m lateral distance, 0.30 m outlet depth and 0.1 mm/day till conductivity. These are design assumptions rather than site measurements.

## Hybrid forcing and local site metadata

- Model forcing: `forcing_hybrid/all_hourly.nc`, SHA-256 `49d81ef31d40f0e0e5bc6db45b25b4cc906b72e0f3342960dacfba7fec007ac2`. Packed int16 CPL_BYPASS forcing, hourly, one point, 26,280 noleap hours for 2004–2006. Audit flags identify BASE versus GSWP3 source per timestep. Full methods, retrieval provenance and checksums are in `forcing_hybrid/README.md`, `validation.json`, `extraction_manifest.json` and `checksums.sha256`.
- User-supplied BASE/BADM zip is preserved unchanged at `forcing_preflight/AMF_US-Ivo_BASE-BADM_4-5.zip`, SHA-256 `e50c94871d456edd756e12d488590753ab412b6f25e942671e39ade33ebf161c`.
- The GSWP3 fill source is the approved Pathfinder shared GSWP3 dataset. Nearest grid cell is zero-based `[316,408]`, center 68.25 N, 204.25 E; source files are 3-hourly monthly noleap grids. The model point remains at the AmeriFlux site coordinates, so the forcing cell is offset by about 0.2365 degrees latitude.
- **ZBOT caveat:** the BASE archive did not include BIFVARINFO measurement-height metadata. `ZBOT=10 m` is an explicit helper default, not a measured US-Ivo tower height.
- `inputdata_overlay/` is experiment-local. It supplies US-Ivo rows to AmeriFlux, Peatlands and fluxnet_shuttle_peatlands PTCLM tables using the AmeriFlux BIF location values (68.4865 N, −155.7503 E, 568 m); site PFT values are overridden by each config. Other shared inputdata is symlinked through the overlay. The shared `/Users/zdr/models/inputdata` tree and E3SM source were not modified.
- The current Shuttle catalog snapshot has no US-Ivo row. This workflow uses the approved BASE/GSWP3 hybrid; it does not claim Shuttle provenance.

## Observations

- GTN-P/CALM Ivotuk U26 (PID `alt/21`, dataset 285) official CSV archive, extracted CSV and metadata JSON are staged in `observations/`. See `observations/README.md` for source, CC BY 4.0 attribution, coverage and checksums.
- Archive SHA-256: `a77945af9416951fb2642c82e32ef7579ed95941ff820f2d1bc9a2157f14e357`. Provider coverage is 19 sampling dates from 2000-09-22 through 2024-08-13 on an 11 × 11 grid at 100 m spacing, in cm. It is a CALM grid product, not a tower-footprint time series.
- WTD field constraints are metadata only: wet plots about 2 cm above surface; dry plots about 9 cm below. No WTD time series was fabricated.

## Launch status and logs

All chains use suffix `cnp_150ad_150final_1850_2006`. The default prefix is `USIVO_DEFAULT_ELM_LAUNCH_CNAD_20261117`; corrected replacement prefixes are `USIVO_PEAT_SEDGE_SHRUB_TWO_UNIT_LAUNCH_CNAD_20261117` and `USIVO_JULES_MOSS_SEDGE_SHRUB_TWO_UNIT_LAUNCH_CNAD_20261117`.

- Default chain container: `32432e5de2931ce951089314ba4b443144dd4928b7bf1cc4a5ef16583f234ae5`; log `logs/normal-default-chain.log`. Its accelerated CN phase completed successfully at 02:21:46 UTC; OLMT proceeded to CNP final spinup, now in setup/submission/run.
- Superseded original peat run: container `1cd6cef9603c669f9a12a470b80547f3fa8e31d664ffea30a9184fbe3a853763`; log `logs/normal-peat-chain.log`. Stopped by user instruction while its original four-topounit AD phase was active. Case/run files and log are preserved.
- Superseded original JULES/moss run: container `a210446d2ec2ffb656f78d34f44ff3c07777c2cb80f579e61e7d225664fd656a`; log `logs/normal-jules-chain.log`. Stopped by user instruction while its original four-topounit AD phase was active. Case/run files and log are preserved.
- Corrected peat replacement: container `206a7fe9868cd86c55f67bef65de853a76cf44107cff710e0db4629f4f2b93c5`; log `logs/normal-peat-two-unit-chain.log`. Its latest log reached `Submitting case` for AD after building the verified two-topounit surface; no failure logged. `model execution starting` was not yet confirmed at the last check.
- Corrected JULES/moss replacement: container `90ed01ad5e7e1167a7447beeac9a50ef8c786318290e30a322f0059a1ab6b1d2`; log `logs/normal-jules-two-unit-chain.log`. Its latest log reached `Submitting case` for AD after building the verified two-topounit surface; no failure logged. `model execution starting` was not yet confirmed at the last check.
- Current CIME roots remain `/output/e3sm_cases` and `/output/e3sm_run` in Docker volume `elmoutput`. CaseStatus files are under `/output/e3sm_cases/<case-name>/CaseStatus`; run directories are `/output/e3sm_run/<case-name>/run`.

## Monitoring addendum (2026-11-18 02:15 UTC)

- All three first-phase `lnd.log` files show active hourly timesteps with no fatal error in the latest tails. Latest simulated dates: default AD `0056-05-26` (`nstep=485280`); peat AD `0026-11-10`; JULES/moss AD `0024-05-26`.
- The model logs warn that the requested PIO PnetCDF read of `surfdata.nc` and `clm_params.nc` is unavailable in this container's NetCDF build, then successfully retry with NetCDF I/O. These were successful fallback reads, not run failures.
- Preflight-only CIME cases and two early build directories remain in the Docker output volume; they are not part of the current launched chains. All replacements use fresh case prefixes and the normal OLMT workflow.
- **History settings:** the default config used the earlier explicit `hist_nhtfrq=-24` and `hist_mfilt=365` options; it was left untouched after the new guidance. The corrected peat/JULES configs omit explicit history cadence and file-layout overrides. Diagnostic-variable requests remain configured in their variable lists.
- **Monitoring update (2026-11-18 02:21 UTC):** the default accelerated CN spinup completed successfully; its `CaseStatus` records `model execution success` and `case.run success` at 02:21:46, followed by `case.submit success` at 02:21:48. The default OLMT container remains active and is continuing the chain. Peat and JULES accelerated spinups were still active at approximately years 82 and 77, respectively.

## Two-topounit correction addendum

- Per user direction, the original peat/JULES runs were stopped and marked superseded. Their four-topounit surfaces remain preserved with those partial runs.
- The replacement configs set `sitegroup=fluxnet_shuttle_peatlands`; this is the supported OLMT builder path for two bog topounits at HUMHOL sites. Fresh setup-only preflights confirmed dimensions, order, area fractions, elevations, peat depths, bog flags and PFT area in all phases before the replacement chains were launched. No E3SM source or shared inputdata was modified.
- **Replacement-start update (2026-11-18 02:27 UTC):** corrected peat AD reached `case.run starting` / `model execution starting` at 02:27:21; corrected JULES/moss AD reached the same state at 02:27:28. Both replacement containers were Up; no simulated date had yet been sampled.

## JULES relaxation and transient gate addendum (2026-11-18)

- Per lead approval, a JULES-only three-cycle CNP/RD/CTC relaxation ran 0151→0154→0157→0160 using the same patched executable and a fresh case per 3-year phase. Containers: `4f8cd7ddea28` (`RELAX3_REPAIRGATE_BUILDFIX`, model success), `a7ef715ea0d6` (`RELAX3_CYCLE2`, model success), and `3c9876b65036` (`RELAX3_CYCLE3`, model success). Detailed case paths, checksums, profiles and inventory deltas are in `relaxation_plan/README.md`.
- Corrected verification uses only active bog columns and levels with centers within `TopounitPeatDepth`: five layers to 0.30 m in hollow and six layers to 0.50 m in hummock. At 0160, actual upper-peat density is 20.024–24.752 kg C m-3 in hollow and 20.091–85.381 in hummock, versus targets 20/21.63 and 20/21.63/77.35 kg C m-3. `PEAT_HYD_BD` in those cells is 35.76–44.20 and 35.88–152.46 kg m-3, within the logged 35–210 range. Nine-year state inventory changes were +0.07118% C, +0.009114% N and +0.0002886% P; C13/C14 are absent and N/A. These are state deltas, not closed budgets.
- A setup-only transient preflight verified the effective namelist dates and restart: `RUN_STARTDATE=1850-01-01`, `RUN_REFDATE=0160-01-01`, `STOP_OPTION=nyears`, `STOP_N=157`, `REST_N=157`, `CONTINUE_RUN=FALSE`, CNP `spinup_state=0`, and the 0160 short restart alias. The parameter file checksum and two-topounit surface matched. History frequency/mfilt remained OLMT defaults.
- The corrected JULES transient was launched normally with fresh prefix and the verified executable. It stopped at 1895-06-03 00:00 on the model water-balance check: `nstep=397894`, `errh2o=-4.9341470575263446e-003` mm (stop threshold `1e-4` mm). CIME status is `model execution error`; no final transient restart exists. Case/run/log outputs are preserved; no retry or source/science change was made.
