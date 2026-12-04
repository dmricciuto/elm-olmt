# SPRMOSS moss-intercepted P deposition member 1 test

## Design

- Local OLMT member `g00001` maps to source ensemble member `g00007`, sample row 1.
- Start from the saved accelerated CN restart at 0101-01-01 and run 20 years of final CNP spinup, ending 0121-01-01.
- Retain the reference case's US-SPR, RD nutrient competition, CTC decomposition, hourly coupling, moss understory, paired bog multicanopy, and low-moss setup.
- Prescribed P deposition is `/projects/hpcl-cli185/world-shared/e3sm/inputdata/sites/US-SPR/pdep.nc`, verified locally as `PDEP_year=0.01 gP m-2 yr-1`; the staged remote file SHA-256 is `945ba81d77688fcafe504e3aadaa1d1ddf2b6e09dff5604caf0800565e24851a`.
- Set `moss_pdep_soluble_fraction=0.75` in both the unique parameter file and OLMT config override.
- Request daily history for `PDEP_TO_PPOOL_pft`, `PDEP_TO_SMINP_col`, `PPOOL_pft`, `FPG_P_col`, and `MOSSLITRP_vr_col`.

## Inputs and paths

- Config: `configs/production.cfg`.
- One-row sample matrix: `samples_member1.txt`; it is copied from row 1 of the saved 43-row reference matrix.
- Parameter list: `../..` within the remote OLMT checkout at `tests/ensemble/parm_list_SPRUCE_moss_phys512_lowmoss_20261112.txt`.
- Unique parameter copy: `parameters/clm_params_member1.nc`, copied from the remote reference parameter file, then set to `moss_pdep_soluble_fraction=0.75` in this unique file. Remote NCO output confirms the scalar is 0.75; its SHA-256 is `ba5c88958041f4ddb5b1d4c18feb8881fa784ab29e66f58ef96e4dc545bbf245`.
- Source restart: `/scratch/hpcl-cli185/zdr/e3sm_run/UQ/ensembles/SPRMOSS_PHYS512_LOWMOSS_THINSNOWFIX100AD_20261130_US-SPR_ICB1850CNRDCTCBC_ad_spinup/g00007/SPRMOSS_PHYS512_LOWMOSS_THINSNOWFIX100AD_20261130_US-SPR_ICB1850CNRDCTCBC_ad_spinup.elm.r.0101-01-01-00000.nc`.
- Source member parameter file: `/scratch/hpcl-cli185/zdr/e3sm_run/UQ/ensembles/SPRMOSS_PHYS512_LOWMOSS_THINSNOWFIX100AD_20261130_US-SPR_ICB1850CNRDCTCBC_ad_spinup/g00007/clm_params_00007.nc`.
- Expected CIME case: `SPRMOSS_PDEP_MEMBER1_TEST_20261202_US-SPR_ICB1850CNPRDCTCBC`.
- Case path: `/scratch/hpcl-cli185/zdr/e3sm_cases/SPRMOSS_PDEP_MEMBER1_TEST_20261202_US-SPR_ICB1850CNPRDCTCBC`.
- Member output path: `/scratch/hpcl-cli185/zdr/e3sm_run/UQ/ensembles/SPRMOSS_PDEP_MEMBER1_TEST_20261202_US-SPR_ICB1850CNPRDCTCBC/g00001`.
- The reserved unique prefix root supplied for this experiment is `/scratch/hpcl-cli185/zdr/e3sm_run/UQ/ensembles/SPRMOSS_PDEP_MEMBER1_TEST_20261202`; OLMT appends the CIME case name before the `g00001` member directory.
- Planned isolated E3SM source root in config: `/scratch/hpcl-cli185/zdr/e3sm_run/UQ/source_checkouts/SPRMOSS_PDEP_MEMBER1_TEST_20261202/E3SM-Peatlands-Microbe`.

## Preflight and status

- The row 1 sample maps to source member `g00007`; the existing audit compared all five values in the 43-row matrix with source parameter files and verified them. Row 1 values are `flnr[14]=0.11443361217630327`, `flnr[3]=0.1264389353647844`, `br_mr_pft[14]=2.8125378951725564e-06`, `br_mr_pft[18]=1.0928337722907323e-06`, and `br_mr_pft[3]=2.3396408604416074e-06`.
- The corrected `CNRDCTCBC` restart and source `clm_params_00007.nc` exist remotely. The erroneous `CNPRDCTCBC` restart path is absent.
- The PDEP file was staged to the exact configured inputdata path; checksum matches the local source.
- Output and case roots were absent during preflight. No OLMT case setup or model launch has occurred.
- The local working E3SM branch is `b47f78e1ad524a80d11806f62f9a78ca5eef3bc0` atop the production base `dcc4faf5c28f19538e59456ad0a3c2296bef2c89`; relevant source changes are uncommitted. The parent is preparing a new isolated worktree; this experiment does not modify the shared remote model checkout.
