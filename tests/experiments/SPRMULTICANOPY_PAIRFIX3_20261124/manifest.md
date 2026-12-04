# Paired-bog tree mapping and energy-accumulator restart test

This experiment tests the paired-bog repair from the annual restarts produced
by `SPRMULTICANOPY_FAILURE_DIAG3_20261124`.

## Intended changes

1. Tree absorption is normalized across every active tree donor in the full
   hummock/hollow pair using one pair-area denominator.
2. Shrub and other vascular-understory absorption remains normalized and
   closed within each receiving topounit.
3. Physical reflection remains local and is calculated from the local shared
   tree target, local understory target, and local lower-surface absorption.
4. The strict soil-energy guard uses an area-weighted paired-bog accumulator
   for the shared-overstory control volume while retaining and reporting each
   local column residual. No local soil heat flux or storage is changed.

All parameter values, forcing, timestep, surface data, and other science
settings match the three-member diagnostic experiment.

## Restart tests

| New member | Original member | Restart | Required end date |
|---|---:|---|---|
| `g00001` | 2 | `0075-01-01` | at least `0076-01-01` |
| `g00002` | 393 | `0079-01-01` | at least `0080-01-01` |
| `g00003` | 7 | `0011-01-01` | at least `0012-01-01` |

The repair passes this stage only if all three members cross their former
failure date without relaxing any radiation or energy-balance tolerance.

## Result

The final aligned-source regression completed on Pathfinder as Slurm job
`1374322`. Members `g00001`, `g00002`, and `g00003` produced restarts dated
`0076-01-01`, `0080-01-01`, and `0012-01-01`, respectively, with the original
strict water and energy balance guards active.

Tracing identified a stand-alone fen-moss surface-vapor mapping error during
partial-snow transitions. The atmospheric lower-surface flux was already
area weighted, but its snow/soil receiver diagnostics could be scaled again
after moss removed the duplicate bare-ground pathway. Hydrology now remaps
that authoritative flux to a per-snow-area value when resolved snow exists,
or to a per-exposed-area soil value otherwise. This conserves both
condensation and evaporation across changes in snow-cover state.

Temporary per-timestep moss, Richards-solver, and column water-state traces
were removed after diagnosis. The standard strict abort diagnostics and the
paired-overstory energy-closure diagnostics remain.

Final run root:

`/scratch/hpcl-cli185/zdr/e3sm_run/UQ/ensembles/SPRMULTICANOPY_PAIRFIX36_20261124_US-SPR_ICB1850CNRDCTCBC_ad_spinup_restart`
