# SPRUCE paired-bog APAR mapping: smoke and selected-five AD50 test

## Purpose

Correct the mapping from the topounit-scale paired-bog radiation cascade back
to ELM's disjoint biological patches. The shared tree and local understory
operators conserve shortwave energy at topounit scale; the new mapping scales
each patch's sunlit and shaded leaf-APAR profile consistently with the
vegetation absorption assigned to that patch. Total vegetation absorption
retains stem absorption, while leaf APAR preserves the native leaf/stem split.

## Provenance

- E3SM checkout: `/Users/zdr/models/E3SM-Peatlands-reconstruct`
- E3SM base commit: `dcc4faf5c28f19538e59456ad0a3c2296bef2c89`
  with the current intentional dirty multicanopy changes.
- OLMT checkout: `/Users/zdr/models/elm-olmt`
- OLMT base commit: `896b599b0caf994664ae874763220c65c17d1ae7`
  with current intentional test and analysis additions.
- Docker image: `elmv3:latest` (`linux/arm64`).
- Executable SHA-256:
  `ec3b8f89df8d46fc9399e70984b455ce8041bbbefa3f7364162284304dc9012a`.
- Parameter base:
  `parameter_files/clm_params_Peatlands_Microbe_20260924.nc`.
- Forcing:
  `SPRUCE_data/2024_version_noleap_shared_precip_em1_p06_p07/plot07`.

## Smoke test

- Config:
  `tests/config_files/SPRUCE_multicanopy_aparmap_smoke_1ad_20261124.cfg`.
- One-year cold-start accelerated CN spinup at hourly coupling.
- Exact source-member-140 parameter file.
- Water, energy, C, N, and P budget checks remained enabled.
- Terminal restart: `0002-01-01`.
- Maximum daily PFT residuals over the full first year:
  - `MC_APAR_CLOSURE`: `1.064e-16 W m-2`.
  - `MC_SW_CLOSURE`: `2.605e-14 W m-2`.

## Five-member test

- Config:
  `tests/config_files/SPRUCE_multicanopy_aparmap_selected5_ad50_20261124.cfg`.
- Members are the same source rows `140, 306, 387, 438, 494` used in the
  previous comparison. The five staged parameter vectors match the sample file
  exactly (`max absolute difference = 0`).
- Exact 50-year cold-start accelerated CN spinup, hourly coupling,
  `nyears_ad_carbon_only=10`, shared precipitation, 100% fen moss, and five
  members executed concurrently.
- Effective member namelists have `dtime=3600`, `spinup_state=1`,
  `suplnitro='NONE'`, `suplphos='ALL'`, `use_moss_understory=.true.`, and
  `use_paired_bog_multicanopy=.true.`.
- Every member wrote a `0051-01-01` ELM restart.
- Maximum annual closure residual across all members:
  - `MC_APAR_CLOSURE`: `3.067e-16 W m-2`.
  - `MC_SW_CLOSURE`: `7.678e-16 W m-2`.

## Analysis

Results are under
`tests/analysis/paired_bog_multicanopy_selected5_ad50_20261124/aparmap_results`.
The matched pre-change results are under the sibling `pre_aparmap_results`
directory.

The correction approximately doubled year-50 hummock shrub NPP in all five
members (range `+83%` to `+129%`). Members 387 and 438 reached year-50 hummock
shrub TLAI/NPP of `1.52/156` and `0.98/104`, respectively. Hollow shrub NPP
also increased by `104%` to `238%`, but absolute values remained negligible
(`0.045` to `0.279 g C m-2 yr-1`) and no hollow shrub exceeded TLAI 0.05.
Thus the APAR accounting error was consequential but is not the sole cause of
hollow shrub failure. Bog moss remained alive in every member; changes in
year-50 moss NPP ranged from `-12%` to `+8%`.
