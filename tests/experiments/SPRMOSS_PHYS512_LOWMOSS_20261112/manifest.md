# SPRMOSS_PHYS512_LOWMOSS_20261112 experiment manifest

## Authorization and status

- Authorized action: replace the canceled old ensemble with this new 512-member ensemble; preserve old cases and outputs.
- Old final-spinup Slurm job: 1163543, canceled by the lead. Do not delete its cases or outputs.
- Current status (2026-11-12): Corrected CN-AD/CNP-final cases are setup and preflighted. After the failed Big Loop launch and project-mount diagnosis below, the same cases were queued on Pathfinder PF nodes. AD job `1171798` is pending for resources; final job `1171799` is pending on `afterok:1171798`. Both request four PF nodes, 128 tasks per node, 512 tasks total, and reuse the verified executable.
- Manifest created before remote preparation and launch.

## Revisions and machine

- OLMT local and Pathfinder checkout: `/Users/zdr/models/elm-olmt` and `/projects/hpcl-cli185/proj-shared/zdr/elm-olmt`, commit `896b599b0caf994664ae874763220c65c17d1ae7`; local/remote working tree dirty; preserve existing changes.
- E3SM source: `/projects/hpcl-cli185/proj-shared/zdr/experiments/SPRMOSS_PHYS1000_20261112/E3SM-Peatlands-Microbe`, commit `dcc4faf5c28f19538e59456ad0a3c2296bef2c89`; dirty working checkout and executable; preserve and verify the exact existing executable before reuse.
- Machine: Pathfinder `pflogin1.ornl.gov`; login shell; Slurm account `hpcl-cli185`.
- Case root: `/scratch/hpcl-cli185/zdr/e3sm_cases`.
- Run root: `/scratch/hpcl-cli185/zdr/e3sm_run`.
- Inputdata root: `/projects/hpcl-cli185/world-shared/e3sm/inputdata`.
- Existing executable reused: `/scratch/hpcl-cli185/zdr/e3sm_run/SPRMOSS_PHYS1000_20261112_US-SPR_ICB1850CNPRDCTCBC_ad_spinup/bld/e3sm.exe`, SHA-256 `89831849bc391dc7b6b08d0df80a08164fe6ee76ccce262bdf998521f0b09a24`; size 28,546,584 bytes; timestamp 2026-11-12 11:22:52 -0500. New cases point to this EXEROOT; no rebuild is planned.

## Design

- Unique case prefix: `SPRMOSS_PHYS512_LOWMOSS_20261112`.
- Site: US-SPR, AmeriFlux, hourly (`tstep=1`, verify effective ATM_NCPL=LND_NCPL=24).
- Ensemble: 512 Latin-hypercube samples, 5 physiology factors; 512 members concurrent (one rank/member), expected 128 ranks/node and 4 nodes. The pinned machine XML originally advertised 84/84; the lead authorized changing only the isolated experiment checkout Pathfinder entry to MAX_TASKS_PER_NODE=128 and MAX_MPITASKS_PER_NODE=128. Live Big Loop nodes have 128 CPUs; the lower-memory type has 257,000 MB. Old ensemble member peak MaxRSS was about 798 MB, so 128 ranks use about 102 GB, with exclusive node allocation. Verify generated Slurm batch requests four nodes × 128 tasks/node.
- Stages: 200-year accelerated CN spinup then 200-year normal CNP final spinup; no transient stage. The accelerated CN phase uses ALL supplemental P and normal nutrient-limited CNP final phase uses NONE, as configured by OLMT. Preserve predecessor restart dependency and balance checks.
- Other inherited options to verify in effective case: 100% fen moss; 25% tree gap; shared bog tree/shrub moss shading enabled; hourly step; two history tapes, annual output at -8760 frequency with 200 records per stage; restart at stage boundary.
- Required histories: `GPP,NPP,TLAI,LEAF_MR,FROOT_MR,MR,AR,FPG,FPG_P,PPOOL,NPOOL,TOTVEGC,TOTCOLC,TOTSOMC,TOTLITC,ZWT,PEAT_C_DENSITY,DOMC_vr,MOSSLITRC_vr` on both tapes.
- Balance checks: retain baseline config behavior (`do_budgets=.false.`; do not disable or alter any checks beyond baseline).

## Factors and parameter mapping

- `flnr[14]`: 0.037006792125437624 .. 0.14017724289938494 (0.33 .. 1.25 times base 0.11214179431950795).
- `flnr[3]`: 0.049140920111207305 .. 0.14742276033362192.
- `br_mr_pft[14]`: 2.0707561589588927e-6 .. 6.2122684768766785e-6.
- `br_mr_pft[18]`: 0.8e-6 .. 2.5e-6 gC/gN/s.
- `br_mr_pft[3]`: 2.1505636147322648e-6 .. 6.4516908441967944e-6.
- No reference control is included because the base moss MR lies outside the narrowed moss bounds.
- LHS generator: standard-library Python random, seed 20261112, independent shuffled strata and within-stratum jitter in each dimension; row index maps to ensemble member by OLMT reader order.

## Artifacts

- Config: `/Users/zdr/models/elm-olmt/tests/config_files/SPRUCE_moss_phys512_lowmoss_200ad_200final_20261112.cfg`
- Parameter list: `/Users/zdr/models/elm-olmt/tests/ensemble/parm_list_SPRUCE_moss_phys512_lowmoss_20261112.txt`
- Samples: `/Users/zdr/models/elm-olmt/tests/ensemble/samples_SPRUCE_moss_phys512_lowmoss_20261112.txt`
- Expected case root: `/scratch/hpcl-cli185/zdr/e3sm_cases/SPRMOSS_PHYS512_LOWMOSS_20261112_US-SPR_ICB1850CNRDCTCBC_ad_spinup`
- Expected run ensemble: `/scratch/hpcl-cli185/zdr/e3sm_run/UQ/ensembles/SPRMOSS_PHYS512_LOWMOSS_20261112_US-SPR_ICB1850CNRDCTCBC_ad_spinup`; final stage uses the analogous `...CNPRDCTCBC` path.
- Launch helper: `tests/experiments/SPRMOSS_PHYS512_LOWMOSS_20261112/launch_lowmoss_via_olmt.py`, copied to Pathfinder. Run from `/projects/hpcl-cli185/proj-shared/zdr/elm-olmt` with `/projects/hpcl-cli185/proj-shared/zdr/conda/envs/OLMT_pf/bin/python` after verifying the compute-node project mount and checking for active matching jobs. The helper submits AD then CNP final with `afterok` dependency and asserts reusable executable hash, pkl/case XML and 4×128 settings.
- Expected jobs: record AD and final spinup Slurm IDs, dependency, node request, queue/account, terminal dates after submission.

## Remote OLMT compatibility patch

- The remote checkout originally lacked the configured `ad_spinup_nutrients` handling, final CNP `suplphos=NONE` default, and `postprocessing.variables=false` normalization. The lead authorized a minimal targeted patch to `elm_olmt.py` and `model_ELM/main.py`; original remote files are preserved as `elm_olmt.py.pre_lowmoss` and `model_ELM__main.py.pre_lowmoss` in this experiment directory. Remote Python syntax compilation succeeded. The original isolated E3SM machine config is preserved as `config_machines.xml.pre_128`; the Pathfinder block now sets MAX_TASKS_PER_NODE=MAX_MPITASKS_PER_NODE=128.
- The first setup-only pass used CNP AD. It submitted no jobs. Its log is preserved as `setup_only_cnp_ad_pre_correction.log`; its cases, run roots, ensemble roots, and pkl files were removed by exact unique-prefix paths. The corrected CN-AD setup completed successfully after that cleanup.

## Verification gates

1. Parse config; compare its options against the baseline; check exact five bounds, 512 sample rows, sample strata, and that each sample is inside bounds.
2. Copy the reviewed config, parameter list, samples, and manifest to the Pathfinder checkout and validate exact hashes/paths.
3. Confirm source revisions and dirty state, machine settings, input paths, existing build/executable provenance and options; do not rebuild unless exact reuse cannot be validated. A narrow lead-authorized remote OLMT patch supplies explicit `ad_spinup_nutrients` parsing, `variables=false` handling, and final CNP `suplphos=NONE`; original remote files are preserved as `.pre_lowmoss` backups in this experiment directory.
4. Generate CN-AD and CNP-final cases without submission, inspect effective namelists and parameter files for representative members (including spinup_state, phosphorus mode, timestep, moss/shading settings, history streams, restart), and inspect generated batch script for four nodes × 128 tasks/node and 512 one-rank members.
5. Submit both stages through OLMT/CIME with dependency. Record job IDs and monitor all 512 members through terminal output/restart evidence.

## Launch attempt and compute-node filesystem blocker

- The reviewed helper submitted AD job `1169741` and dependent final job `1169742` on four Big Loop nodes with 512 tasks. AD job `1169741` failed immediately with exit code 127 before ELM started; the final job was canceled because its `afterok` dependency could never succeed.
- The AD batch log is saved locally as `ad_1169741_slurm.log`. It reports that the compute node could not find the OLMT Python under `/projects/hpcl-cli185/proj-shared/...` or the case's CIME `xmlchange` symlink, which points into the same project filesystem.
- Independent one-rank checks on `blc040`, `blc070`, and `blc117` could not access `/projects/hpcl-cli185`. The login node can access it and has the NFS mount; compute nodes show `/projects` autofs without the `hpcl-cli185` mount. `/scratch` remains mounted. This is an external filesystem availability issue, not an ELM model failure.
- Before resubmission, run a one-rank compute-node check for both the OLMT Python and CIME `xmlchange` targets. Once they are accessible, confirm no matching active job, then rerun the launch helper. Do not resubmit into a missing project mount.

## Node-type project mount comparison

- A matched one-rank Slurm test on `blc040` could access `/home/zdr` and `/scratch/hpcl-cli185/zdr`, but not `/projects/hpcl-cli185` or the OLMT Python beneath it. The same project access failure was also observed on `blc070` and `blc117`.
- A matched one-rank test on `pfc025` could access `/projects/hpcl-cli185` and execute/read the OLMT Python path. The singular `/project/hpcl-cli185` path was absent on both node types.
- `pfc025` reports 128 CPUs and Slurm feature `PF`; Big Loop nodes report feature `BL`. At this check, the 128-core pfc pool had zero idle nodes (four mixed, 22 allocated, and two in other states). A four-node exclusive pfc ensemble would therefore queue until four full nodes become available.
- This is evidence of node-type-specific project mount availability during the test, not confirmation of an intentional policy change. The prior successful AD ensemble used `blc040`, so that node had worked with the project-backed batch script earlier the same day.

## PF queue submission

- The OLMT multi-node constraint now accepts `OLMT_PATHFINDER_MULTINODE_CONSTRAINT=PF` for this experiment, with BL retained as the default. The launch helper sets PF, regenerates both batch scripts, checks `#SBATCH --constraint=PF`, and then submits through OLMT. The patch and helper are in this experiment directory; remote launch output is `launch_pf_20261112.log`.
- Slurm verified both jobs request `Features=PF`, `NumNodes=4`, `NumTasks=512`, and `NtasksPerN:B:S:C=128:0:*:*`. The final job has `Dependency=afterok:1171798`.
- At submission, AD was `PENDING (Resources)` and final was `PENDING (Dependency)`. No model run or result is yet confirmed.
