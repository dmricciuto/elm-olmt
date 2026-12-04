# SPRUCE paired-bog multicanopy full BGC spinup

## Design

- Site: US-SPR, three topounits (fen, hollow, hummock).
- Phase 1: requested 150-year accelerated decomposition spinup; full forcing
  cycles make the effective length 153 years. Nutrient mode is CN and
  `spinup_state=1`.
- Phase 2: requested 150-year final spinup; effective length 153 years.
  Nutrient mode is CNP/RD/CTC, `spinup_state=0`, and supplemental N and P are
  both disabled.
- Physics: tracked production SPRUCE Microbe configuration and parameter file,
  with `use_paired_bog_multicanopy=.true.` as the explicit experimental switch.
- Output: annual gridcell and PFT histories for all simulated years. PFT tape
  contains GPP, NPP, TLAI, ELAI, TOTVEGC, FPG, FPG_P, moss FPSN/PAR/water,
  and moss evaporation, with PFT and topounit metadata.
- Water, energy, carbon, and nutrient budget checks remain active.

## Provenance

- Config: `tests/config_files/SPRUCE_multicanopy_full_bgc_150ad_150final_20261123.cfg`
- E3SM checkout: `/Users/zdr/models/E3SM-Peatlands-reconstruct`
- E3SM base HEAD: `dcc4faf5c28f19538e59456ad0a3c2296bef2c89`, dirty working tree
- OLMT checkout: `/Users/zdr/models/elm-olmt`
- OLMT HEAD: `896b599b0caf994664ae874763220c65c17d1ae7`, dirty working tree
- Container: `elmv3:latest` (`linux/arm64`)
- Executable: `/Users/zdr/models/e3sm_cases/MULTICANOPY_COMPILE_20261123/bld/e3sm.exe`
- Executable SHA-256: `561abce7a8bcd1892e85f9693bc7b49d8f820a95e5ffc33ae2c11bf473a2d6b3`
- Parameter file: `parameter_files/clm_params_Peatlands_Microbe_20260924.nc`
- Parameter SHA-256: `480fcd116000ced8304f205dfc7a4202db3825d71c82b56d52c6d40c7e614a9d`
- Forcing: `SPRUCE_data/2024_version_noleap_shared_precip_em1_p06_p07/plot07`
- Coupling: hourly (`ATM_NCPL=LND_NCPL=24`).

## Preflight

Both generated cases passed `preview_namelists`. Effective stage lengths are
153 years with restarts written at the stage boundaries. The accelerated case
uses compset `ICB1850CNRDCTCBC`, `spinup_state=1`; the final case uses
`ICB1850CNPRDCTCBC`, `spinup_state=0`. The paired multicanopy and moss
understory switches are enabled in both phases. Final spinup has
`suplnitro='NONE'` and `suplphos='NONE'`.
