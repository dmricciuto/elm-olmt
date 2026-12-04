# Paired bog multicanopy runtime smoke

## Design

Two local Docker OLMT cases exercise the new paired-bog multicanopy canopy-flux path.

| ID | Role | `use_paired_bog_multicanopy` | Config |
|---|---|---:|---|
| `baseline_v7` | Control | `.false.` | `tests/config_files/SPRUCE_paired_bog_multicanopy_baseline_smoke_20261123.cfg` |
| `multicanopy_v12` | Layered-radiation variant | `.true.` | `tests/config_files/SPRUCE_paired_bog_multicanopy_multicanopy_smoke_20261123.cfg` |

Both cases use the same US-SPR plot07 shared-precipitation forcing for 2015, hourly timesteps, CNP/RD/CTC, Microbe methane, C14, the tracked peatland-Microbe parameter file, and `do_budgets=.true.`. Physical PFT fractions are 3/5/14/18 = 48/18.6667/33.3333/0%; zero-area PFT 18 carries the bog moss-understory state, while `spruce_fen_moss_fraction=100` supplies standalone fen moss. Both are cold starts because the available mature restart predates the moss-understory state.

## Provenance

- OLMT checkout: `/Users/zdr/models/elm-olmt`.
- E3SM checkout: `/Users/zdr/models/E3SM-Peatlands-reconstruct`, branch `dmricciuto/elm/peatland-multicanopy`, base HEAD `dcc4faf5c28f19538e59456ad0a3c2296bef2c89`, plus the current working-tree implementation.
- Container: `elmv3:latest`, `linux/arm64`.
- Shared executable: `/Users/zdr/models/e3sm_cases/MULTICANOPY_COMPILE_20261123/bld/e3sm.exe`; its final incremental build completed successfully from the current dirty source.
- Runtime output: Docker volume `elmoutput`, under `/output/paired_bog_multicanopy_smoke_20261123/{baseline_v7,multicanopy_v12}`.

## Intended-difference allowlist

The two cases differ only in case/run paths, case prefix, and `use_paired_bog_multicanopy`. After normalizing paths and prefixes, generated `lnd_in` differs only in that switch. Surface and parameter NetCDF variable arrays are identical; raw checksums differ because OLMT writes case-specific metadata/history attributes.

## Topology verification

The generated surface data identify topounits 0/1/2 as boardwalk fen/hollow/hummock. Their bog flags are 0/1/1, elevations are 464.95/465.00/465.15 m, and area fractions are 0.42160/0.19666/0.38174. Therefore only the hollow/hummock pair satisfies the multicanopy topology gate; the fen is excluded. Lone-bog, three-bog, equal-elevation, and non-peat layouts also fall back to the legacy path by construction.

## Runtime result

- Both current cases report `model execution success` and `case.run success` and wrote terminal 2016-01-01 restart files.
- No NaN, fatal, or water/energy/carbon mass-balance error was found in either land/model log.
- The maximum recorded `MC_SW_CLOSURE` magnitude over paired-bog patches is 2.7e-14 W m-2. The tree, understory, and lower-surface multicanopy diagnostics are exactly zero on the fen.
- Annual-mean absorbed shortwave in both cold-start bog units is approximately 22.13 W m-2 in the tree layer, 9.74 W m-2 in the vascular understory, and 69.59 W m-2 at the moss/ground lower surface; reflected shortwave is 16.52 W m-2.
- During the nominally snow-free days 121--300, the largest difference between the PAR passed to moss photosynthesis and the layered lower-surface PAR diagnostic is 7.7e-6 W m-2 (single-precision history output). Fully snow-covered host patches are intentionally excluded from the canopy filter, so exposed-moss PAR and FPSN remain zero even though the underlying snow/ground surface still absorbs shortwave.
- The disabled `baseline_v7` history is bit-for-bit identical to the earlier `baseline_v4` for every common numerical variable, confirming that the final defensive moss-overlay guard and radiation restructuring are inactive when the switch is false.
- The cold-start variant has a mean first-layer bog soil-temperature response of about -0.44 K and brief winter differences up to 12.3 K relative to the control. Those transients require a mature-restart evaluation and are not interpreted as a scientifically valid temperature response.
- The budget-enabled smoke exposed and fixed a pre-existing C14 restart collision: shared `ENDCB` is now registered only during the C12 carbon-state pass rather than once per active isotope.

This test validates topology gating, initialization, a full annual cycle,
restart writing, conservative tree-shrub-lower-surface shortwave partitioning,
and budget stability. It does not yet constitute scientific validation of the
flux or temperature response.
