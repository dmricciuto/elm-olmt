# Paired-bog thin-snow vapor regression

## Purpose

Correct the stand-alone fen-moss water imbalance exposed by the 512-member
cold-start ensemble and repeat both cold-start and mature-restart regressions
with all strict balance checks active.

## Source and intended change

- Local source: `/Users/zdr/models/E3SM-Peatlands-reconstruct`.
- Pathfinder snapshot:
  `/projects/hpcl-cli185/proj-shared/zdr/experiments/SPRMULTICANOPY_THINSNOWFIX4_20261130/E3SM-Peatlands-Microbe`.
- Base snapshot:
  `/projects/hpcl-cli185/proj-shared/zdr/experiments/SPRMULTICANOPY_PAIRFIX3_20261124/E3SM-Peatlands-Microbe`.
- Base commit: `dcc4faf5c28f19538e59456ad0a3c2296bef2c89` with the
  previously validated multicanopy changes.
- Intended source difference: only
  `components/elm/src/biogeophys/HydrologyNoDrainageMod.F90`.
- Scientific settings, forcing, timestep, surface data, parameters, and
  balance tolerances remain unchanged.

For `snl >= 0`, `SoilHydrologyMod` explicitly uses a hydrologic snow fraction
of zero and applies `qflx_evap_grnd` over the non-ponded area. The repaired
stand-alone-moss mapping therefore divides its area-weighted retained vapor
flux by `1-frac_h2osfc`, not by
`1-frac_sno_eff-frac_h2osfc`. This prevents the thin-snow share from being
removed twice.

## Regression matrix

| Test | Initial state | Required result |
|---|---|---|
| Cold start | Failed ensemble member 1 parameter vector, model year 1 | Complete `0002-01-01` restart with no balance abort |
| Original member 7 | `0011-01-01` restart | Complete `0012-01-01` restart |
| Original member 2 | `0075-01-01` restart | Complete `0076-01-01` restart |
| Original member 393 | `0079-01-01` restart | Complete `0080-01-01` restart |

All tests use hourly coupling and the shared-precipitation plot-07 SPRUCE
forcing. The three restart tests retain the original member-specific
parameters and restart states. Water, energy, C, N, and P balance checks are
not relaxed.

## Paths

- Cold-start config:
  `tests/config_files/SPRUCE_multicanopy_thinsnowfix_cold1_20261130.cfg`.
- Cold-start case:
  `/scratch/hpcl-cli185/zdr/e3sm_cases/SPRMULTICANOPY_THINSNOW_COLD1_20261130_US-SPR_ICB1850CNRDCTCBC_ad_spinup`.
- Cold-start run:
  `/scratch/hpcl-cli185/zdr/e3sm_run/SPRMULTICANOPY_THINSNOW_COLD1_20261130_US-SPR_ICB1850CNRDCTCBC_ad_spinup/run`.
- Restart-test run root:
  `/scratch/hpcl-cli185/zdr/e3sm_run/UQ/ensembles/SPRMULTICANOPY_THINSNOWFIX4_20261130_US-SPR_ICB1850CNRDCTCBC_ad_spinup_restart`.

## Results

- Fresh Pathfinder executable built successfully from the corrected snapshot:
  `/scratch/hpcl-cli185/zdr/e3sm_run/SPRMULTICANOPY_THINSNOW_COLD1_20261130_US-SPR_ICB1850CNRDCTCBC_ad_spinup/bld/e3sm.exe`.
- Executable SHA-256:
  `570e9c1e3c74ed074b576e4f058f90d2b30dddabeadd8357f39b585fcc8bd4da`.
- Cold-start job `1386216` completed in 21 seconds and wrote the expected
  `0002-01-01` ELM restart. Its land log contains no water-balance,
  soil-energy, paired-energy, or `ENDRUN` error.
- Mature-restart job `1386219` completed in 23 seconds. All three independent
  tasks reported completion and wrote the required restarts:
  - original member 2: `0076-01-01`;
  - original member 393: `0080-01-01`;
  - original member 7: `0012-01-01`.
- No mature member `e3sm_log.txt` contains a water-balance, soil-energy,
  paired-energy, unknown-error, or `ENDRUN` failure.
- The correction therefore passes the cold-start thin-snow regression and all
  three previously saved failure-date regressions without changing a balance
  tolerance.
