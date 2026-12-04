# SPRUCE LOWMOSS thin-snow-fix 512-member AD100 rerun

## Authorization and purpose

The user authorized resubmission of the unchanged 512-member, 100-year
accelerated-spinup ensemble after the thin-snow stand-alone-moss correction
passed the cold-start and three saved-year regressions.

## Provenance

- E3SM snapshot:
  `/projects/hpcl-cli185/proj-shared/zdr/experiments/SPRMULTICANOPY_THINSNOWFIX4_20261130/E3SM-Peatlands-Microbe`.
- Base commit: `dcc4faf5c28f19538e59456ad0a3c2296bef2c89` with the
  validated multicanopy and thin-snow changes.
- Reused executable:
  `/scratch/hpcl-cli185/zdr/e3sm_run/SPRMULTICANOPY_THINSNOW_COLD1_20261130_US-SPR_ICB1850CNRDCTCBC_ad_spinup/bld/e3sm.exe`.
- Executable SHA-256:
  `570e9c1e3c74ed074b576e4f058f90d2b30dddabeadd8357f39b585fcc8bd4da`.
- Regression evidence:
  `tests/experiments/SPRMULTICANOPY_THINSNOWFIX4_20261130/manifest.md`.

## Design

- Production config:
  `tests/config_files/SPRUCE_moss_phys512_lowmoss_thinsnowfix100ad_20261130.cfg`.
- Preflight config:
  `tests/config_files/SPRUCE_moss_phys512_lowmoss_thinsnowfix100ad_20261130_preflight.cfg`.
- Parameter list:
  `tests/ensemble/parm_list_SPRUCE_moss_phys512_lowmoss_20261112.txt`.
- Samples:
  `tests/ensemble/samples_SPRUCE_moss_phys512_lowmoss_20261112.txt`.
- The five parameter ranges, all 512 rows, row ordering, forcing, surface
  structure, PFT fractions, and physics options are unchanged from the failed
  run. The only intended difference is the corrected executable.
- Stage: 100-year accelerated CN spinup only, including 10 initial carbon-only
  years; hourly CPL_BYPASS coupling.
- Resources: four exclusive PF nodes, 128 one-rank members per node.
- Completion: 512 terminal `0101-01-01` ELM restarts, no member model errors.

## Launch record

- Setup-only preflight completed successfully on 2026-11-30. The generated
  effective configuration was verified to use `spinup_state = 1`,
  `suplnitro = 'NONE'`, `suplphos = 'ALL'`, `dtime = 3600`, two annual
  history tapes, paired-bog multicanopy, and a 0.25 tree-gap fraction.
- The generated ensemble launcher requested four exclusive PF nodes with 128
  tasks per node. The preflight pickle contained a `(5, 512)` sample array;
  its transpose matched the source `(512, 5)` sample file exactly.
- Production submission: Pathfinder Slurm job `1386384`, submitted
  2026-11-30 with no dependency.
- Slurm accepted `NumNodes=4`, `NumCPUs=512`, `NumTasks=512`, and
  `CPUs/Task=1`. Initial state was `PENDING (Priority)`.
- Case directory:
  `/scratch/hpcl-cli185/zdr/e3sm_cases/SPRMOSS_PHYS512_LOWMOSS_THINSNOWFIX100AD_20261130_US-SPR_ICB1850CNRDCTCBC_ad_spinup`.
- Ensemble output root:
  `/scratch/hpcl-cli185/zdr/e3sm_run/UQ/ensembles/SPRMOSS_PHYS512_LOWMOSS_THINSNOWFIX100AD_20261130_US-SPR_ICB1850CNRDCTCBC_ad_spinup`.
- Job `1386384` remained pending for priority on PF nodes and was canceled at
  the user's request. The unchanged case was resubmitted with Pathfinder's
  BLC feature (`BL`) as job `1386442`. Slurm accepted four nodes, 512 CPUs,
  and 512 tasks; its initial state was `PENDING (Priority)`.
- Pending job `1386442` was subsequently moved in place to partition and QoS
  `hpcl-cli185`, retaining the `BL` constraint and the same allocation. It
  began running on `blc[173-176]` with all 512 tasks.
