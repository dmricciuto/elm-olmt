# SPRMOSS_PHYS512_LOWMOSS_APARMAP100AD_20261123 prelaunch manifest

## Launch record

- Submitted 2026-11-23 as Pathfinder Slurm job `1369547`.
- Resource request: four exclusive Big Loop nodes, 128 ranks per node, 512 concurrent single-rank members, 24-hour limit.
- Fresh build job `1369544` completed successfully on `pfc031`; executable: `/scratch/hpcl-cli185/zdr/e3sm_run/SPRMOSS_PHYS512_LOWMOSS_APARMAP100AD_20261123_US-SPR_ICB1850CNPRDCTCBC_ad_spinup/bld/e3sm.exe`.
- Production job began on `blc137`–`blc140`. Early audit found no fatal member logs; member 1 had advanced into model year 6.
- Completion criterion: all 512 member directories contain the year-100 end restart `*.elm.r.0101-01-01-00000.nc`.

## Status and gate

- Authorized scope: rerun the existing 512-member Pathfinder LOWMOSS ensemble with the new paired-bog topounit-to-patch APAR code, for 100 years of accelerated-decomposition spinup only.
- No treatments, surrogate fitting, or postprocessing are requested. Source staging and launch are lead-controlled and require the checks below.
- Launch gate: lead must confirm the dedicated E3SM source snapshot has been staged on Pathfinder and review the generated config/preflight before job submission.
- Source staging is not confirmed: the read-only Pathfinder generic E3SM checkout `/projects/hpcl-cli185/proj-shared/zdr/E3SM-Peatlands-Microbe` is at `e0622cf88bebc325f4f0aafbaf47cf51f080f134` with 43 dirty paths; inspection found none of the local paired-bog APAR markers (`mc_apar_closure_patch`, `mapped_apar`, `find_paired_bog_topounits`). The prior experiment checkout under `experiments/SPRMOSS_PHYS1000_20261112` is at `dcc4faf5c28f19538e59456ad0a3c2296bef2c89`; inspected relevant source files also lack the marker names.

## Revisions and paths

- Local OLMT root `/Users/zdr/models/elm-olmt`, base HEAD `896b599b0caf994664ae874763220c65c17d1ae7`, dirty; preserve all existing changes.
- Pathfinder OLMT root `/projects/hpcl-cli185/proj-shared/zdr/elm-olmt`, HEAD `896b599b0caf994664ae874763220c65c17d1ae7`; baseline config and ensemble sample/parameter files exist there.
- Local E3SM checkout `/Users/zdr/models/E3SM-Peatlands-reconstruct`, base HEAD `dcc4faf5c28f19538e59456ad0a3c2296bef2c89`, dirty; the task-specific APAR source is in local uncommitted changes and must not be altered here.
- Host `pflogin1.ornl.gov`; all remote inspection used a login shell. Account `hpcl-cli185`.
- Proposed modelroot after lead-controlled staging: `/projects/hpcl-cli185/proj-shared/zdr/experiments/SPRMOSS_PHYS512_LOWMOSS_APARMAP100AD_20261123/E3SM-Peatlands-Microbe`.
- Inputdata: `/projects/hpcl-cli185/world-shared/e3sm/inputdata`.
- Case root: `/scratch/hpcl-cli185/zdr/e3sm_cases`.
- Run root: `/scratch/hpcl-cli185/zdr/e3sm_run`.
- Dedicated build root assigned by OLMT: `/scratch/hpcl-cli185/zdr/e3sm_run/SPRMOSS_PHYS512_LOWMOSS_APARMAP100AD_20261123_US-SPR_ICB1850CNPRDCTCBC_ad_spinup/bld`; omit an explicit `exeroot` so OLMT builds a new executable from the staged source rather than treating the path as a prebuilt executable.

## Design retained from baseline

- Baseline config: `tests/config_files/SPRUCE_moss_phys512_lowmoss_200ad_200final_20261112.cfg`.
- Baseline parameter list: `tests/ensemble/parm_list_SPRUCE_moss_phys512_lowmoss_20261112.txt`.
- Baseline 512-row samples: `tests/ensemble/samples_SPRUCE_moss_phys512_lowmoss_20261112.txt`.
- Baseline sample SHA-256: `1898444aa48013f765a75bcdbe545b8c6a794fd64b1e64be8a49ba117a7f6a86`; parameter-list SHA-256: `f46276fa208d7648897580274c89f5cba410e9aa6112f034a1e8acc8d20f9b66`. Both match the Pathfinder files.
- Non-submitting checks: config parsed with `RawConfigParser`; confirmed 100/0/0 phase lengths, 512 members, 512 data rows, exact 5-column parameter mapping, all sample values within parameter bounds, AD CN retained.
- Keep the exact original five-parameter vectors, sample ordering, forcing, surface/topology, PFT fractions, hourly timestep, and ad-spinup CN mode.
- Planned phase lengths: `nyears_ad=100`, `nyears_final=0`, `nyears_trans=0`; no treatments.
- Keep baseline native annual history stream selections and output settings, with each tape sized to 100 annual records for this shorter stage. No surrogate or postprocessing requested.
- Base config has `nutrients=CNP`, `ad_spinup_nutrients=CN`, `nutrient_comp=RD`, `soil_decomp=CTC`; accelerated mode and effective `spinup_state` still require case-generation checks before launch.
- Baseline uses US-SPR, `tstep=1`, fen moss 100%, `spruce_fen_moss_fraction=100`, `bog_tree_gap_fraction=0.25`, the 2024 no-leap shared-precip forcing, and `maxpatch_pft=22`.
- Intentional new-code switch: replace the old shared tree/shrub moss shading switches with `use_paired_bog_multicanopy=.true.`. This activates the conservative paired-bog multicanopy/APAR mapping validated in the local one-year and selected-five smoke tests.

## Unique paths

- Config: `/Users/zdr/models/elm-olmt/tests/config_files/SPRUCE_moss_phys512_lowmoss_aparmap100ad_20261123.cfg`.
- Proposed CIME case: `/scratch/hpcl-cli185/zdr/e3sm_cases/SPRMOSS_PHYS512_LOWMOSS_APARMAP100AD_20261123_US-SPR_ICB1850CNPRDCTCBC_ad_spinup`.
- Proposed run ensemble: `/scratch/hpcl-cli185/zdr/e3sm_run/UQ/ensembles/SPRMOSS_PHYS512_LOWMOSS_APARMAP100AD_20261123_US-SPR_ICB1850CNPRDCTCBC_ad_spinup`.
- A read-only remote check found no existing paths matching this unique case or ensemble prefix at preparation time.

## Resource recommendation and unresolved checks

- The prior isolated ensemble checkout already contains the corrected Pathfinder machine entry `MAX_TASKS_PER_NODE=128`, `MAX_MPITASKS_PER_NODE=128`; the dedicated snapshot must preserve it.
- For 512 one-rank members, request four 128-core Pathfinder nodes so all members run concurrently. Verify the generated batch script and Slurm limits before launch.
- Prior member peak MaxRSS was ~798 MB. At 74 ranks/node this is ~59 GB/node, below the earlier PF node memory figure of 257,000 MB; recheck current node memory and whole-node allocation policy.
- Before launch, confirm source path/revision/dirty state and that the staged working tree contains the requested APAR mapping; verify build CPP flags/compiler provenance, generated effective `lnd_in` (`spinup_state`, CN, hourly `ATM_NCPL=LND_NCPL=24`), all sample-to-member parameter files, forcing and surface/domain files, annual history tapes, case paths, and generated resource request.
- Launch command to be supplied only after the source-staging confirmation and lead config review. The existing 200+200-year two-phase helper is not applicable to this 100-year AD-only design without review.
