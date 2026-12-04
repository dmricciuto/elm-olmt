# SPRUCE paired-multicanopy selected-five 50-year AD comparison

## Purpose

Test whether any of the five previously selected alive/target-moss-NPP LOWMOSS
parameter vectors can establish the paired hummock/hollow moss overlay under the
current multicanopy code and current tracked SPRUCE defaults. Development runs
are restricted to a 50-year accelerated CN spinup; no final spinup, transient,
or treatment cases are generated.

## Fixed design

- E3SM checkout: `/Users/zdr/models/E3SM-Peatlands-reconstruct`, commit
  `dcc4faf5c28f19538e59456ad0a3c2296bef2c89`, with the current intentional
  dirty multicanopy implementation.
- OLMT checkout: `/Users/zdr/models/elm-olmt`, commit
  `896b599b0caf994664ae874763220c65c17d1ae7`, with current intentional changes.
- Docker image: `elmv3:latest`; shared executable:
  `/code/e3sm_cases/MULTICANOPY_COMPILE_20261123/bld`.
- Current base parameter file:
  `parameter_files/clm_params_Peatlands_Microbe_20260924.nc`.
- Five source members, in local-member order:

| Local member | Source member | flnr shrub | flnr spruce | br_mr shrub | br_mr moss | br_mr spruce |
|---|---:|---:|---:|---:|---:|---:|
| g00001 | 140 | 0.0486584 | 0.0821554 | 3.01039e-6 | 1.13011e-6 | 3.84975e-6 |
| g00002 | 306 | 0.0477834 | 0.1271724 | 2.66509e-6 | 0.845503e-6 | 5.29465e-6 |
| g00003 | 387 | 0.0836675 | 0.0506273 | 6.15377e-6 | 0.932292e-6 | 2.52024e-6 |
| g00004 | 438 | 0.0607026 | 0.0621378 | 3.44745e-6 | 1.10479e-6 | 3.45637e-6 |
| g00005 | 494 | 0.0551446 | 0.1030471 | 3.92143e-6 | 0.882920e-6 | 4.74511e-6 |

- Exact 50-year cold-start accelerated CN spinup, hourly coupling,
  `nyears_ad_carbon_only=10`, current shared precipitation, 100% fen moss,
  and paired-bog multicanopy enabled.
- Intended member differences are limited to the five tabled parameters.
- Native annual PFT-resolved history is retained for LAI/NPP analysis.

## Paths

- Launch config: `tests/config_files/SPRUCE_multicanopy_selected5_ad50_20261124.cfg`
- Setup-only config:
  `tests/config_files/SPRUCE_multicanopy_selected5_ad50_preflight_20261124.cfg`
- Samples:
  `tests/ensemble/samples_SPRUCE_moss_phys512_lowmoss_fulltreat_20261120.txt`
- Parameter list:
  `tests/ensemble/parm_list_SPRUCE_moss_phys512_lowmoss_20261112.txt`
- Run root: `/output/paired_bog_multicanopy_selected5_ad50_20261124/e3sm_run`
- Case root: `/output/paired_bog_multicanopy_selected5_ad50_20261124/e3sm_cases`

## Preflight and status

Setup-only validation passed. CIME resolves `STOP_N=REST_N=50`, hourly
`ATM_NCPL=LND_NCPL=24`, `spinup_state=1`, paired multicanopy and moss
understory enabled, cold-start `finidat`, supplemental N `NONE`, and
accelerated-spinup supplemental P `ALL`. All five staged member parameter
files match their selected sample rows, and only `flnr` and `br_mr_pft`
variables differ from the common base parameter file. Model launch is the
next authorized step.
