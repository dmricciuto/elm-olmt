# JULES three-year repair gate

This staged JULES-only relaxation workflow runs three consecutive 3-year CNP/RD/CTC phases from the corrected two-topounit final-spinup restart. The nine-year relaxation is complete. The corrected 1850–2006 JULES transient was launched from the 0160 restart, then stopped at a water-balance error in 1895; the matched non-JULES run remains separate.

## Input restart

Source case completed final spinup successfully at 2026-11-18 02:43:50 UTC (`model execution success`, `case.run success`, `case.submit success`). The ELM restart has `spinup_state=0` and the same two-topounit layout as the target treatment. Companion CPL restart and `rpointer` files are preserved in the source run directory.

- Case: `USIVO_JULES_MOSS_SEDGE_SHRUB_TWO_UNIT_LAUNCH_CNAD_20261117_US-Ivo_ICB1850CNPRDCTCBC_cnp_150ad_150final_1850_2006`
- ELM restart: `/output/e3sm_run/USIVO_JULES_MOSS_SEDGE_SHRUB_TWO_UNIT_LAUNCH_CNAD_20261117_US-Ivo_ICB1850CNPRDCTCBC_cnp_150ad_150final_1850_2006/run/USIVO_JULES_MOSS_SEDGE_SHRUB_TWO_UNIT_LAUNCH_CNAD_20261117_US-Ivo_ICB1850CNPRDCTCBC_cnp_150ad_150final_1850_2006.elm.r.0151-01-01-00000.nc`
- ELM restart SHA-256: `78eb5300b14086841021adccc6304fb5cee8db156580c7836ad503973f110f03`
- Matching CPL restart: same directory and case basename with `.cpl.r.0151-01-01-00000.nc` (91,552 bytes).

## Runtime gate config

`US-Ivo_jules_relax3_repair_gate.cfg` uses a fresh case prefix and fresh executable root. It uses `ICB1850CNPRDCTCBC`, CNP/RD/CTC, a three-year run starting at model year 151, and full-cycle alignment. It points to the completed JULES final-spinup restart and retains the approved two-topounit geometry, PFTs, parameter file, compaction/JULES/moss settings and hybrid forcing. No AD phase is run; the input restart already has `spinup_state=0`. The prepared transient remains CNP/RD/CTC and branches from the terminal relaxation restart.

The config adds `PEAT_C_DENSITY`, `PEAT_C_TARGET_DENSITY`, `PEAT_C_BURIAL_FLUX` and `SOM_ADV_COEF` to the existing history variable list. It does not set `hist_nhtfrq` or `hist_mfilt`. C/N/P state inventories will be compared from the input and terminal ELM restarts using active columns and their weights, separately by topounit. This reports pool changes; it is not a claim of internal budget closure. Current restarts contain no C13/C14 state variables, so those inventories are N/A and no isotope options are added.

## Verification after the gate

1. Confirm successful CIME completion, restart at `0154-01-01`, `spinup_state=0`, same surface/topounit/PFT mapping, and no missing/NaN/negative peat density or target values.
2. Compare `PEAT_C_DENSITY` with `PEAT_C_TARGET_DENSITY` by depth and topounit; report profile ranges, weighted deviations, and change from restart baseline. Confirm target parameters remain 20/90 kg C m-3, 0.25 m acrotelm and 0.10 m transition width; do not invent a tolerance before seeing patched-code behavior.
3. Check `PEAT_C_BURIAL_FLUX` and `SOM_ADV_COEF` are finite and physically directed/consistent with the density excess; summarize any nonzero layer/interface ranges.
4. Compare C/N/P restart pools by topounit using layer thickness, column weights and active PFT weights rather than summing concentrations directly. Record each pool and total changes over three years. C13/C14 are N/A because absent from the source restart.
5. Stop at the three-year gates for lead review; after the explicit follow-up authorization, prepare the corrected transient but do not launch it until separately approved.

## First 3-year runtime gate (completed 2026-11-18)

The first attempt failed before namelist preview because the full source restart path exceeded the ELM `finidat` string limit. A second attempt used the short alias but had an explicit fresh `exeroot`; OLMT treated that as an already built shared root, and CIME reached model execution without an executable. Both failed cases and logs are preserved. The successful third attempt used the short alias, a fresh prefix, and a blank config-level `exeroot`, allowing OLMT to build normally.

- Successful container: `usivo_olmt_jules_relax3_repair_gate_buildfix_20261118`, ID `4f8cd7ddea28fcf17eae02a563f4eef5f470cce8e3f2bede22152b0d645a9f12`, exited 0.
- Log: `../logs/jules-relax3-repair-gate-buildfix.log`.
- Case: `USIVO_JULES_RELAX3_REPAIRGATE_BUILDFIX_20261118_US-Ivo_ICB1850CNPRDCTCBC_cnp_relax3_from151`.
- Run: `/output/e3sm_run/USIVO_JULES_RELAX3_REPAIRGATE_BUILDFIX_20261118_US-Ivo_ICB1850CNPRDCTCBC_cnp_relax3_from151/run`.
- CIME: `case.build success` 03:25:49; `model execution starting` 03:25:50; `model execution success` / `case.run success` 03:26:04 UTC. The terminal restart is `...elm.r.0154-01-01-00000.nc`, SHA-256 `22827eb29d1dd6eedd1c869ba2b01154ca03ebe494f301e5e3f47bd1bcfc853d`; matching CPL restart SHA-256 `7e5434916a8a68c498fb3a04867fda3489136362abb999cbce311a4cc3469ca1`.
- Built executable SHA-256: `0c3f9b6d71c6fb7521c5999a9490b0d35cc9e0052ee2e94a5a618fe36af2434c`.
- Start and terminal density records are daily h3 boundary records at model days 0 (year 151) and 1095 (year 154). The printed order is level 1–10, in kg C m-3. Target: `[20,20,20,20,21.63,77.35,90,90,90,90]`. Hollow actual: `[242.69,242.73,243.08,244.14,244.56,243.18,241.38,240.82,243.18,0]` → `[31.55,53.44,71.38,81.80,88.00,480.61,241.36,240.81,243.18,0]`. Hummock actual: `[496.13,496.49,497.84,499.11,496.76,489.85,479.49,468.74,458.67,0]` → `[44.16,90.31,129.10,151.89,163.58,219.55,950.99,468.72,458.67,0]`. The equal-level mean absolute relative error fell 631.4%→222.5% in hollow and 1364.1%→440.5% in hummock. This is substantial movement toward target in upper layers, but not convergence: several deeper densities remain far above target, and one target-positive layer reports zero density. No pass tolerance was assumed.
- Across the full three years, h3 `PEAT_C_BURIAL_FLUX` was finite on 10,950 cells, range 0–0.002666 g C m-2 s-1, mean 2.504e-4 in year 151; year 153 range 0–0.001346 and mean 1.071e-4. `SOM_ADV_COEF` range was 0–5.442e-9 m s-1, mean 7.409e-10 in year 151; year 153 range 0–4.713e-9 and mean 6.480e-10.
- Restart total-column state (`totcolc`, `totcoln`, `totcolp`; includes vegetation per source state definitions), weighted by column/topounit weights and 0.43/0.57 topounit areas, changed C 857173.908→857386.604 g C m-2 (+0.02481%), N 42539.981→42540.466 g N m-2 (+0.001141%), and P 1067.537847→1067.538867 g P m-2 (+0.00009555%). These are state inventory deltas, not a closed flux budget. C13/C14 variables were absent from both boundary restarts.
- No matched longer relaxation or transient has been launched. The next authorized step is a second three-year cycle from the 0154 terminal restart, using a short unique restart alias and the verified gate executable.

## Second 3-year runtime gate (completed 2026-11-18)

The second cycle starts from the 0154 terminal restart above, uses the unique short alias `/output/restart_aliases/usivo_20261118_gate/JULES_RELAX3_END.elm.r.0154-01-01-00000.nc`, and sets cfg-level `exeroot` to the first gate's successful build. Alias and source restart SHA-256 both equal `22827eb29d1dd6eedd1c869ba2b01154ca03ebe494f301e5e3f47bd1bcfc853d`. The shared executable SHA-256 is `0c3f9b6d71c6fb7521c5999a9490b0d35cc9e0052ee2e94a5a618fe36af2434c`.

- Config: `US-Ivo_jules_relax3_cycle2.cfg`; log: `../logs/jules-relax3-cycle2.log`.
- Container: `usivo_olmt_jules_relax3_cycle2_20261118`, ID `a7ef715ea0d60fd130723a2cef7e51c79579a941431d1f8e4ed112ecea1fdc30`, exited 0.
- Case: `USIVO_JULES_RELAX3_CYCLE2_20261118_US-Ivo_ICB1850CNPRDCTCBC_cnp_relax3_from154`; run directory is `/output/e3sm_run/<case>/run`. `case.setup` succeeded, OLMT reused the verified EXEROOT (`BUILD_COMPLETE=TRUE`), and model execution succeeded 03:34:20–03:34:33 UTC.
- Terminal ELM restart `...elm.r.0157-01-01-00000.nc`, SHA-256 `516038339ae611cba711535d29044085ecf31eb8d0658347c0b7bc3c6b2c1bd2`; matching CPL restart SHA-256 `92247087e7492c4fb387be7f808bf5f7968faa49ab329d8378e19d8ac0fdc7ac`. `spinup_state=0`.
- Density target by level remains `[20,20,20,20,21.63,77.35,90,90,90,90]` kg C m-3. Start (0154) → terminal (0157), hollow: `[31.55,53.44,71.38,81.80,88.00,480.61,241.36,240.81,243.18,0]` → `[20.92,24.03,27.83,32.08,37.34,546.09,241.33,240.80,243.18,0]`; hummock: `[44.16,90.31,129.10,151.89,163.58,219.55,950.99,468.72,458.67,0]` → `[21.57,27.13,35.21,44.54,54.41,115.77,1098.28,468.71,458.67,0]`. Mean absolute relative error over ten target-positive levels fell 222.51%→140.89% in hollow and 440.45%→249.42% in hummock. Shallow levels move close to target; deeper levels still substantially exceed target, and the deepest target-positive output level remains zero.
- **Hydraulic clamp status needs review:** the model log reports configured `PEAT_HYD_BD` range 35–210 kg m-3. The terminal restart's `PEAT_HYD_BD` diagnostic, masked to target-positive cells, has 200 finite values spanning 35–1590.624 kg m-3: 73 equal the 35 minimum, 11 strictly between bounds, none equal 210, and 116 above 210. No explicit clamp warning appears in the run log. This suggests the upper bound is not reflected in this field for those cells, or the diagnostic/mask semantics differ; do not claim clamp success without code-owner interpretation.
- `PEAT_C_BURIAL_FLUX` yearly daily-history range/mean: year 154, 0–9.1849e-4 / 6.7831e-5 g C m-2 s-1; year 156, 0–3.9574e-4 / 2.5180e-5. At the terminal record, nonzero depth profiles are hollow `[1.27e-6,4.32e-6,1.20e-5,2.93e-5,6.18e-5,0…]` and hummock `[1.74e-6,7.14e-6,2.28e-5,5.90e-5,1.29e-4,2.48e-4,0…]`. Terminal `SOM_ADV_COEF` is nonnegative with maximum `2.367e-9 m/s` in hummock and `1.656e-9 m/s` in hollow.
- Grid-area-weighted total-column state changed from 0154 to 0157: C 857386.604→857724.279 g C m-2 (+337.675; +0.039384%), N 42540.466→42542.473 g N m-2 (+2.007; +0.004717%), P 1067.538867→1067.539894 g P m-2 (+0.001027; +0.00009621%). These are state inventory deltas, not a closed flux budget. C13/C14 remain N/A.
- No transient or longer relaxation has been launched. Stop for lead review before proceeding.

## Corrected peat-only density/clamp interpretation

The earlier broad density summaries above included mineral layers outside the modeled peat depths and are not the gate criterion. Per lead direction, evaluate only active bog columns and layers whose centers fall within each `TopounitPeatDepth`: hollow depth 0.30 m, five soil centers; hummock depth 0.50 m, six centers. Both topounits have `TopounitIsBog=1`, and each has one active column with topounit weight 1.0. MAPE is a simple equal-layer mean over these active peat layers.

- At 0157, corrected `PEAT_HYD_BD` ranges are 37.36–66.66 kg/m3 (hollow) and 38.51–206.69 kg/m3 (hummock), with all active peat layers within the reported 35–210 kg/m3 clamp range. None are exactly at either bound. The previous broad 35–1590 kg/m3 result counted mineral layers and is superseded.
- The final 0160 profiles shown below meet the active-peat gate. Deeper soil layers are outside the topounit peat-depth mask and do not block the transient.

## Third and final relaxation cycle (completed 2026-11-18)

- Config: `US-Ivo_jules_relax3_cycle3.cfg`; log: `../logs/jules-relax3-cycle3.log`.
- Container: `usivo_olmt_jules_relax3_cycle3_20261118`, ID `3c9876b65036ea439ba7255fba4dc27e19f7b4c1a44efdb7902836f10deb9094`, exited 0. It reused the verified EXEROOT; model execution succeeded 03:40:07–03:40:21 UTC.
- Case: `USIVO_JULES_RELAX3_CYCLE3_20261118_US-Ivo_ICB1850CNPRDCTCBC_cnp_relax3_from157`.
- Input restart alias: `/output/restart_aliases/usivo_20261118_gate/JULES_RELAX3_CYCLE2_END.elm.r.0157-01-01-00000.nc`, pointing to the cycle-2 terminal restart SHA-256 `516038339ae611cba711535d29044085ecf31eb8d0658347c0b7bc3c6b2c1bd2`.
- Terminal ELM restart: `/output/e3sm_run/USIVO_JULES_RELAX3_CYCLE3_20261118_US-Ivo_ICB1850CNPRDCTCBC_cnp_relax3_from157/run/USIVO_JULES_RELAX3_CYCLE3_20261118_US-Ivo_ICB1850CNPRDCTCBC_cnp_relax3_from157.elm.r.0160-01-01-00000.nc`, SHA-256 `3e8bf21adb8fb4a61d567b02bd082027d420af7b8ae2c495094fc66422fff1a4`; matching CPL restart SHA-256 `ed86f583a1991425f9f9bb718bd038950d21cc333c33a87b4a5d209938674923`. `spinup_state=0`.
- Target profile within peat depths is hollow `[20,20,20,20,21.630]` and hummock `[20,20,20,20,21.630,77.349]` kg C m-3. At 0160, hollow actual is `[20.024,20.955,21.580,22.291,24.752]`; hummock actual is `[20.091,21.218,22.272,23.864,27.520,85.381]` kg C m-3. Equal-layer MAPE from the 0151 restart boundary to 0160 decreased 1098.76%→7.74% in hollow and 2046.30%→12.47% in hummock.
- At 0160, `PEAT_HYD_BD` on the same active peat cells is `[35.757,37.418,38.535,39.803,44.195]` kg/m3 in hollow and `[35.876,37.887,39.769,42.609,49.135,152.456]` in hummock. All are within the logged 35–210 kg/m3 bounds; none are outside or exactly at a bound.
- Third-cycle annual daily-history summaries: year 157 `PEAT_C_BURIAL_FLUX` range 0–2.4817e-4, mean 1.4869e-5 g C m-2 s-1; year 159 range 0–8.9593e-5, mean 4.9764e-6. `SOM_ADV_COEF` means/maxima were 2.8525e-10/2.3660e-9 m/s in 157 and 1.2820e-10/1.2947e-9 m/s in 159.
- Grid-area-weighted total-column state from 0157 to 0160 changed C 857724.279→857784.040 g C m-2 (+0.006967%), N 42542.473→42543.858 g N m-2 (+0.003255%), and P 1067.539894→1067.540928 g P m-2 (+0.00009686%). Across the full nine-year relaxation, C changed 857173.908→857784.040 (+0.07118%), N 42539.981→42543.858 (+0.009114%), and P 1067.537847→1067.540928 (+0.00028862%). These are state inventory deltas, not closed-flux budgets. C13/C14 are N/A.
- The corrected transient was launched from the 0160 ELM restart with an 1850 start date, CNP/RD/CTC, unchanged treatment settings and forcing, and postprocessing focus 2004–2006. It stopped at the water-balance error documented below; no final transient restart was produced.

## Corrected 1850–2006 transient launch (failed 2026-11-18)

The setup-only preflight generated and previewed the effective namelist before submission. It verified `RUN_STARTDATE=1850-01-01`, `RUN_REFDATE=0160-01-01`, `STOP_OPTION=nyears`, `STOP_N=157`, `REST_N=157`, `CONTINUE_RUN=FALSE`, `ATM_NCPL=24`, `finidat=/output/restart_aliases/usivo_20261118_gate/JULES_RELAX9_END.elm.r.0160-01-01-00000.nc`, and `spinup_state=0`. Parameter checksum and surface geometry matched the approved design. Generated `hist_nhtfrq=-8760,-24,-24` and `hist_mfilt=1,365,365` are OLMT defaults; neither was set in the cfg.

- Preflight config/case: `US-Ivo_jules_transient_1850_2006_preflight.cfg` / `USIVO_JULES_TRANS1850_2006_PREFLIGHT_20261118_US-Ivo_ICB20TRCNPRDCTCBC_cnp_trans1850_2006_from0160`; preflight log `../logs/jules-transient-preflight.log`.
- Launch config: `US-Ivo_jules_transient_1850_2006_launch.cfg`.
- Container: `usivo_olmt_jules_transient_1850_2006_20261118`, ID `441dfdffae1499f8e35d697aaf3eac18f4fe094839b5aded34333b72be6054d3`. The wrapper container exited 0 after `case.submit`; CIME `CaseStatus` records `model execution error` and `case.run error`, so the simulation failed.
- Case: `USIVO_JULES_TRANS1850_2006_LAUNCH_20261118_US-Ivo_ICB20TRCNPRDCTCBC_cnp_trans1850_2006_from0160`; run directory `/output/e3sm_run/<case>/run`; log `../logs/jules-transient-1850-2006.log` and CIME log `e3sm.log.261118-034820`.
- The run advanced from 1850 to 1895-06-03 00:00, then stopped in `BalanceCheckMod.F90:513`: water-balance error `nstep=397894`, `local indexc=1`, `errh2o=-4.9341470575263446e-003` mm; ELM's stop threshold is `1e-4` mm. No final 2007 restart or completed 2004–2006 postprocessing was produced. The partial case, run files, and logs are preserved. No retry or code/science-setting change has been made.
