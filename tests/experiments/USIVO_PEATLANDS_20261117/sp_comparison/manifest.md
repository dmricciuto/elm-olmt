# Ivotuk SP peat hydraulics comparison

## Design and controls

Four local Docker OLMT runs use the current dirty E3SM checkout at `/Users/zdr/models/E3SM-Peatlands-Microbe` (symlink target `/Users/zdr/models/E3SM-Peatlands-reconstruct`, commit `dcc4faf5c28f19538e59456ad0a3c2296bef2c89`) and dirty OLMT checkout `/Users/zdr/models/elm-olmt` (commit `896b599b0caf994664ae874763220c65c17d1ae7`). Neither source tree was modified for this comparison.

All cases use the validated hybrid hourly forcing at `../forcing_hybrid/all_hourly.nc`, SHA-256 `49d81ef31d40f0e0e5bc6db45b25b4cc906b72e0f3342960dacfba7fec007ac2`, and parameter base `../../../../parameter_files/clm_params_Peatlands_Microbe_20260924.nc`, SHA-256 `480fcd116000ced8304f205dfc7a4202db3825d71c82b56d52c6d40c7e614a9d`. Model dates are 1992-01-01 through the 2007-01-01 boundary (15 years), corresponding to five complete repetitions of the 2004–2006 three-year noleap forcing. CPL_BYPASS reads the 3-year site cycle and maps earlier model years by its `nyears_spinup=3` index logic; model year 1992 maps to forcing 2004 and 2006 to forcing 2006.

The forcing file contains 26,280 packed-int16 hourly records, with UTC/no-leap time coordinates from 2004 through 2006. Its approved BASE/GSWP3 sources, transformations, per-timestep flags, and checksums are documented under `../forcing_hybrid/`.

Every case uses SP, compset `ICBELMBC`, 24 atmosphere/land coupling steps per day (`tstep=1`, ATM_NCPL=LND_NCPL=24), PFT 19 at 85% and PFT 14 at 15%, no moss, hollow area 0.43 and hummock area 0.57, 0.20 m relief, 0.30 m hollow peat and 0.50 m hummock peat. `MONTHLY_LAI=2.15` is prescribed for both active PFT surface indices (14 and 19) in all months and both topounits. This is the user-selected sensitivity assumption based on Ivotuk MAT vascular LAI `2.15 ± 0.02` measured above moss.

| Treatment | Config | Peat options | Surface / hydraulic parameters |
|---|---|---|---|
| Legacy hydraulics | `configs/US-Ivo_SP_legacy.cfg` | Compaction profile on; JULES hydraulics off | Base-file density targets 20/90 kg C m-3; `hummock_acrotelm_depth=0.20` |
| JULES default | `configs/US-Ivo_SP_jules_default.cfg` | Compaction profile and JULES on | Base-file density targets 20/90 kg C m-3; `hummock_acrotelm_depth=0.20` |
| JULES rho30 | `configs/US-Ivo_SP_jules_rho30.cfg` | Compaction profile and JULES on | Surface/deep targets 16.8/16.8 kg C m-3; hydraulic minimum 30 kg m-3; explicit topounit acrotelm depths 0.30/0.50 m |
| JULES rho50 | `configs/US-Ivo_SP_jules_rho50.cfg` | Compaction profile and JULES on | Surface/deep targets 28/28 kg C m-3; explicit topounit acrotelm depths 0.30/0.50 m |

The selected `hummock_acrotelm_depth=0.20` parameter is retained in every case. No changes are made to OLMT's default `hist_nhtfrq` or `hist_mfilt`. Effective `hist_nhtfrq=-8760,-24,-24` and `hist_mfilt=1,365,365`; ALT, ALTMAX, TSOI, SOILICE, SOILLIQ, ZWT, ZWT_PERCH and FROST_TABLE are in the existing daily history tape (`hist_fincl3`). No unsupported peat density/burial fields are requested in history.

## Case identifiers and launch state

Setup-only input-generation cases (corrected LAI; retained for audit) use prefixes `USIVO_SP_LEGACY_PEAT_HYDRAULICS_LAI215_20261118`, `USIVO_SP_JULES_DEFAULT_LAI215_20261118`, `USIVO_SP_JULES_RHO30_LAI215_20261118`, and `USIVO_SP_JULES_RHO50_LAI215_20261118`. These cases passed surface and namelist validation. CIME refuses to create a normal case over an existing case directory, so the setup-only cases are preserved and the active normal workflows use fresh `_FINAL_20261118` prefixes.

| Treatment | Active case identifier | Run directory | Container / status |
|---|---|---|---|
| Legacy hydraulics | `USIVO_SP_LEGACY_PEAT_HYDRAULICS_LAI215_FINAL_20261118_US-Ivo_ICBELMBC_SP_15yr_1992_2006` | `/output/e3sm_run/USIVO_SP_LEGACY_PEAT_HYDRAULICS_LAI215_FINAL_20261118_US-Ivo_ICBELMBC_SP_15yr_1992_2006/run` | `usivo-sp-legacy-final-20261118`, `fe54d39307cf`; completed successfully (15:04:47–15:06:43 UTC; container exit 0) |
| JULES default | `USIVO_SP_JULES_DEFAULT_LAI215_FINAL_20261118_US-Ivo_ICBELMBC_SP_15yr_1992_2006` | `/output/e3sm_run/USIVO_SP_JULES_DEFAULT_LAI215_FINAL_20261118_US-Ivo_ICBELMBC_SP_15yr_1992_2006/run` | `usivo-sp-jules-default-final-20261118`, `331074c0989f`; completed successfully (15:05:32–15:07:29 UTC; container exit 0) |
| JULES rho30 | `USIVO_SP_JULES_RHO30_LAI215_FINAL_20261118_US-Ivo_ICBELMBC_SP_15yr_1992_2006` | `/output/e3sm_run/USIVO_SP_JULES_RHO30_LAI215_FINAL_20261118_US-Ivo_ICBELMBC_SP_15yr_1992_2006/run` | `usivo-sp-jules-rho30-final-20261118`, `6eea8614c275`; completed successfully (15:05:32–15:07:27 UTC; container exit 0) |
| JULES rho50 | `USIVO_SP_JULES_RHO50_LAI215_FINAL_20261118_US-Ivo_ICBELMBC_SP_15yr_1992_2006` | `/output/e3sm_run/USIVO_SP_JULES_RHO50_LAI215_FINAL_20261118_US-Ivo_ICBELMBC_SP_15yr_1992_2006/run` | `usivo-sp-jules-rho50-final-20261118`, `9a7942367f7b`; completed successfully (15:05:32–15:07:29 UTC; container exit 0) |

All four final cases use shared EXEROOT `/output/e3sm_run/USIVO_SP_LEGACY_PEAT_HYDRAULICS_LAI215_RUN_20261118_US-Ivo_ICBELMBC_SP_15yr_1992_2006/bld`. It came from a successful `case.build`; executable `e3sm.exe` SHA-256 is `23b83df681709c62fa5c74042086a30014708a5b9c64d47c1ee60b4423098303`. The initial execution using that build failed during history initialization because the requested `PEAT_C_DENSITY` field was not registered on the selected tape. The four final cfgs now omit unsupported peat density/burial history variables and retain the requested ALT/ALTMAX, soil temperature/ice/liquid, water table and frost-table diagnostics.

The first wrong-index legacy case (`USIVO_SP_LEGACY_PEAT_HYDRAULICS_20261118_US-Ivo_ICBELMBC_SP_15yr_1992_2006`), the stopped compile attempt, the wrong-history run attempt (`...LAI215_RUN_20261118...`), and the corrected setup-only input cases are preserved. No existing case directories were deleted or overwritten.

## Validation record

Corrected setup-only logs: `logs/US-Ivo_SP_*_setup.log`. CIME effective namelist previews: `logs/USIVO_SP_*_preview.log`. CIME previews reported missing optional routing mapping inputs, but all four normal workflows reached model execution and completed successfully. Corrected surface, parameter, namelist, date, and history values were inspected in the named Docker `elmoutput` volume before execution and again in the final run cases. Launch commands are `python elm_olmt.py --config tests/experiments/USIVO_PEATLANDS_20261117/sp_comparison/configs/US-Ivo_SP_<treatment>.cfg`, executed in the `elmv3` Docker image with `/Users/zdr/models:/code`, the experiment inputdata overlay at `/inputdata`, and named volume `elmoutput:/output`. Exact logs are in `logs/US-Ivo_SP_*_final.log`.

Corrected setup-only surface audit values (hollow, hummock): topounit fractions `[0.43, 0.57]`, elevations `[568.0, 568.2] m`, peat depths `[0.30, 0.50] m`. PCT_NAT_PFT slots 14 and 19 are `[15,15]%` and `[85,85]%` across the two topounits. MONTHLY_LAI at both slots is exactly 2.15 for each of 12 months and both topounits. `hummock_acrotelm_depth` in each generated parameter file is 0.20. Rho30 and rho50 TopounitAcrotelmDepth is `[0.30,0.50] m`; legacy/default remains 0 (prognostic). Generated density parameters are respectively legacy `[20,90,35]`, JULES default `[20,90,35]`, rho30 `[16.8,16.8,30]`, rho50 `[28,28,35]` for surface target, deep target, and hydraulic minimum. Effective namelists report legacy JULES off/compaction on and all JULES variants on/compaction on. Model dates, the ICBELMBC SP workflow, hourly coupling, and daily output fields were verified as above.


## Completed history and postprocessing

All four ELM runs reached 2007-01-01 00:00 and CIME records `model execution success` and `case.run success`. The requested daily fields are present in raw `h2` history: a 2004 file contains ALT, ALTMAX, TSOI, SOILICE, SOILLIQ, ZWT, ZWT_PERCH and FROST_TABLE; TSOI/SOILICE/SOILLIQ dimensions are `(time,levgrnd,column)` and the column fields are `(time,column)`. OLMT wrote Peatlands postprocessed files for every case. Its column postprocessor skipped only TSOI, SOILICE and SOILLIQ because it expects two dimensions; full-depth soil fields remain available in the raw daily history files for analysis.
