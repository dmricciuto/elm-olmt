# Mature paired-bog multicanopy comparison

## Design

| ID | Role | Radiation switch | Start | End |
|---|---|---:|---:|---:|
| baseline | Mature-state control | `.false.` | 2015-01-01 | 2016-01-01 |
| multicanopy | Shared tree + local shrub + common lower surface | `.true.` | 2015-01-01 | 2016-01-01 |

Both cases branch from the same final-spinup member-140 restart and use the
same member parameter file, surface construction, shared-precipitation plot07
forcing, hourly coupling, CNP/RD/CTC biogeochemistry, Microbe methane, C14,
and active water, energy, carbon, and nutrient budget checks. The requested
contrast is multicanopy minus baseline; no other pairwise comparisons are
defined.

## Provenance

- E3SM checkout: `/Users/zdr/models/E3SM-Peatlands-reconstruct`
- E3SM base HEAD: `dcc4faf5c28f19538e59456ad0a3c2296bef2c89`, dirty working tree
- OLMT checkout: `/Users/zdr/models/elm-olmt`
- OLMT HEAD: `896b599b0caf994664ae874763220c65c17d1ae7`, dirty working tree
- Container: `elmv3:latest` (`linux/arm64`)
- Executable: `/Users/zdr/models/e3sm_cases/MULTICANOPY_COMPILE_20261123/bld/e3sm.exe`
- Executable SHA-256: `561abce7a8bcd1892e85f9693bc7b49d8f820a95e5ffc33ae2c11bf473a2d6b3`
- Parameter file: `tests/experiments/SPRMOSS_LOWMOSS_SELECTED5_FULL_20261120/pathfinder_member_params/g00140_clm_params.nc`
- Parameter SHA-256: `ab08337879e292c767825710cc625bebee14f1f2312c084b96c1638945c58dfa`
- Restart: `/output/e3sm_run/UQ/ensembles/SPRMOSS_PHYS5_LOWMOSS_FULLTREAT_DOCKER_20261120_US-SPR_ICB20TRCNPRDCTCBC/g00001/SPRMOSS_PHYS5_LOWMOSS_FULLTREAT_DOCKER_20261120_US-SPR_ICB20TRCNPRDCTCBC.elm.r.2015-01-01-00000.nc`
- Restart SHA-256: `acd423092e828931000dc5a1b4b0428294af3d349f000167b70f9834cfac6259`
- Restart provenance: source LOWMOSS member g00140 after 200-year accelerated
  CN plus 200-year final CNP spinup; it contains the prognostic moss-water and
  current CNP/Microbe/C14 state used by the recent treatment workflow.

## Intended-difference allowlist

Scientific difference: `use_paired_bog_multicanopy=.false./.true.`.
Expected administrative differences are the case prefix and separate case/run
roots. The executable, restart, forcing, parameter arrays, generated surface
and domain arrays, start/end dates, history fields, and all other effective
namelist values must match.

## Paths and expected evidence

- Baseline config: `configs/baseline.cfg`
- Multicanopy config: `configs/multicanopy.cfg`
- Baseline run root: `/output/paired_bog_multicanopy_mature_20261123/baseline_v2/e3sm_run`
- Multicanopy run root: `/output/paired_bog_multicanopy_mature_20261123/multicanopy_v3/e3sm_run`
- Both cases must report `model execution success`, produce daily 2015
  histories and a terminal 2016-01-01 ELM restart, and retain all balance
  checks.
- Analysis will compare area-weighted topounit shortwave closure and
  partition, moss PAR/FPSN and
  water, vegetation GPP/NPP/LAI, lower-surface temperature and evaporation,
  and topounit soil-temperature response.

## Preflight result

Setup-only cases passed before launch. Effective CIME values were
`RUN_STARTDATE=2015-01-01`, `STOP_N=REST_N=1`, and
`ATM_NCPL=LND_NCPL=24`. Domain, surface, dynamic-PFT, ELM parameter, and CNP
parameter variable arrays were identical. After normalizing case-local paths,
the only `user_nl_elm` difference was the intended multicanopy switch.

## Completed result

Both final cases completed through 2016-01-01 with all configured balance
checks active. The disabled case is bit-for-bit identical across every numeric
history variable to the control made before the topounit-aware shortwave
balance check. The enabled case has a maximum paired-topounit shortwave
residual of `2.37e-14 W m-2`; multicanopy diagnostics remain exactly zero on
the fen.

The mature test exposed the next structural task: the lower-surface radiation
exists all year, but moss FPSN is still evaluated only on host patches admitted
to the exposed-vegetation canopy filter. In the hollow, the dead deciduous-tree
and shrub hosts therefore omit their otherwise active moss surface for part of
the year. The next physics phase must calculate moss heat, water, and carbon
fluxes as a column-level lower surface independent of host-PFT survival.

