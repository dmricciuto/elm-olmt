# SPRMOSS low-moss full-treatment 43-member workflow

Status: **local config draft complete; no remote files, cases, builds, or jobs created**. The workflow remains gated on the revised-methane transport regression and lead handoff.

## Source and provenance

- Source ensemble: `/scratch/hpcl-cli185/zdr/e3sm_run/UQ/ensembles/SPRMOSS_PHYS512_LOWMOSS_THINSNOWFIX100AD_20261130_US-SPR_ICB1850CNRDCTCBC_ad_spinup`.
- Source case: `/scratch/hpcl-cli185/zdr/e3sm_cases/SPRMOSS_PHYS512_LOWMOSS_THINSNOWFIX100AD_20261130_US-SPR_ICB1850CNRDCTCBC_ad_spinup`.
- Source code: `/Users/zdr/models/E3SM-Peatlands-reconstruct`, base HEAD `dcc4faf5c28f19538e59456ad0a3c2296bef2c89`, dirty with user working changes. Initial preflight checkout was `/projects/hpcl-cli185/proj-shared/zdr/experiments/SPRMULTICANOPY_THINSNOWFIX4_20261130/E3SM-Peatlands-Microbe`. The lead has since designated `/projects/hpcl-cli185/proj-shared/zdr/experiments/SPRMULTICANOPY_CH4FREEZEFIX_20261130/E3SM-Peatlands-Microbe` for the post-regression cases. No code edits by this workflow.
- OLMT: `/Users/zdr/models/elm-olmt`; Pathfinder OLMT `/projects/hpcl-cli185/proj-shared/zdr/elm-olmt`. Use the current code/provenance from the lead after handoff.
- Completed ensemble audit: `../SPRMOSS_PHYS512_LOWMOSS_THINSNOWFIX100AD_20261130/README.md`. Source sample rows and parameter list are preserved in that analysis directory. Sample SHA256: `1898444aa48013f765a75bcdbe545b8c6a794fd64b1e64be8a49ba117a7f6a86`; parameter-list SHA256: `f46276fa208d7648897580274c89f5cba410e9aa6112f034a1e8acc8d20f9b66`.
- Candidate criterion: model-year-100 bog-mean TLAI > 0.05 for PFTs 3, 5, 14, 18, and annualized bog-mean PFT18 NPP 96–144 g C m⁻² yr⁻¹. These are screening candidates, not calibration optima.
- Retain limitation prominently: **all 43 candidates fail the strict all-four-PFTs-alive check across both hollow and hummock; the complete ensemble audit found zero members meeting it.** Bog means can mask hollow failures.

## Proposed member scope and mapping

Recommendation: run **all 43** candidates. This is the user's default when feasible and is the scientifically defensible scope because it preserves the entire prespecified screen. Do not trim to a smaller set based on performance or outcome. Use local OLMT members g00001–g00043 in ascending source-ID order below; each maps to the same 1-based sample row. The audit verified all 512 source parameter files against their sample rows, and these 43 IDs are included in that verified mapping.

The five parameter values are in the source order `flnr[14]`, `flnr[3]`, `br_mr_pft[14]`, `br_mr_pft[18]`, `br_mr_pft[3]`.

| Local member | Source member | Source sample row | flnr[14] | flnr[3] | br_mr_pft[14] | br_mr_pft[18] | br_mr_pft[3] |
|---|---|---:|---|---|---|---|---|
| 01 | g00007 | 1 | 0.11443361217630327 | 0.1264389353647844 | 2.8125378951725564e-06 | 1.0928337722907323e-06 | 2.3396408604416074e-06 |
| 02 | g00008 | 2 | 0.10892777010975513 | 0.11628520269462839 | 2.1628233925803955e-06 | 9.103981744621347e-07 | 5.703612267750535e-06 |
| 03 | g00020 | 3 | 0.0962966948205844 | 0.13962961896091244 | 2.549045476151795e-06 | 1.4599198325669676e-06 | 2.6452796036146682e-06 |
| 04 | g00021 | 4 | 0.13567381826232938 | 0.08966913329746592 | 4.291609539763176e-06 | 1.0766611194665986e-06 | 3.7008622944541056e-06 |
| 05 | g00029 | 5 | 0.11531635168799145 | 0.1408718728948497 | 4.090867429219152e-06 | 1.0897025845569381e-06 | 4.37009904020661e-06 |
| 06 | g00038 | 6 | 0.13821646497637066 | 0.13985737676347038 | 4.660143097387052e-06 | 9.132625114757707e-07 | 3.8994917936852216e-06 |
| 07 | g00040 | 7 | 0.11342995875492234 | 0.09373782058018945 | 4.5372542431850546e-06 | 9.0399403948466e-07 | 2.3497123374434572e-06 |
| 08 | g00046 | 8 | 0.1123850860255387 | 0.12006545779778383 | 3.1914038319840554e-06 | 1.0200790033369162e-06 | 4.6100943120285575e-06 |
| 09 | g00052 | 9 | 0.07843184110058155 | 0.13737110473304426 | 2.9038101410636697e-06 | 1.3329461511844594e-06 | 2.9932719859377173e-06 |
| 10 | g00076 | 10 | 0.1304797508779188 | 0.09572109691694601 | 5.537576926357082e-06 | 1.0057966175160695e-06 | 3.16821837993222e-06 |
| 11 | g00113 | 11 | 0.11704883783144937 | 0.14646177814960393 | 3.4882397598275845e-06 | 1.155821484751236e-06 | 3.7699671426029675e-06 |
| 12 | g00120 | 12 | 0.09386345355081598 | 0.14563701596517092 | 3.3966498594885978e-06 | 1.119940842334746e-06 | 5.532023675832277e-06 |
| 13 | g00162 | 13 | 0.10525100372640639 | 0.14223883486315703 | 5.524437229104392e-06 | 1.2731553360567545e-06 | 3.2840126776909912e-06 |
| 14 | g00182 | 14 | 0.13938832398855402 | 0.12402859615488365 | 3.311309206860165e-06 | 1.0698759835010811e-06 | 5.020660408217427e-06 |
| 15 | g00196 | 15 | 0.11160631643990471 | 0.09468838833091103 | 2.371986911717436e-06 | 9.362458935021696e-07 | 2.646799663451853e-06 |
| 16 | g00218 | 16 | 0.1061167277370535 | 0.11215489623366906 | 4.755048141752789e-06 | 9.166323805022677e-07 | 2.8948306248169064e-06 |
| 17 | g00219 | 17 | 0.11460920030498614 | 0.12121244899699041 | 5.336371374626546e-06 | 1.3563142887710342e-06 | 2.2751035733643726e-06 |
| 18 | g00250 | 18 | 0.10021997693131457 | 0.14616294483721862 | 4.6444019843959535e-06 | 1.1953861889414588e-06 | 3.555111665614516e-06 |
| 19 | g00253 | 19 | 0.13721682132876636 | 0.11046847132716126 | 3.2698593990202115e-06 | 8.680875734832658e-07 | 3.2911155613002725e-06 |
| 20 | g00264 | 20 | 0.10053768207498853 | 0.13081838431070333 | 3.591949015050494e-06 | 1.0642187752388556e-06 | 6.406171215327912e-06 |
| 21 | g00265 | 21 | 0.12966447864764827 | 0.07732133541849115 | 6.141300280654435e-06 | 8.117056893749518e-07 | 2.20455622493486e-06 |
| 22 | g00298 | 22 | 0.10105914155004223 | 0.12746399921721546 | 5.7830701159976115e-06 | 1.0884638916664796e-06 | 3.4465408475005164e-06 |
| 23 | g00301 | 23 | 0.11058462971035052 | 0.12906058616425506 | 2.6956232213241764e-06 | 1.1640558902829267e-06 | 4.234978047555014e-06 |
| 24 | g00325 | 24 | 0.1218783352459499 | 0.07143454870437631 | 4.136586348576405e-06 | 1.1684757515973053e-06 | 3.7331313426970042e-06 |
| 25 | g00326 | 25 | 0.0972754971384865 | 0.10231406758818949 | 3.3187870728307555e-06 | 8.252164623511564e-07 | 3.306925572354068e-06 |
| 26 | g00328 | 26 | 0.07163886043515462 | 0.07928493293441428 | 2.4789617849827325e-06 | 1.0478829186583907e-06 | 2.661056750274413e-06 |
| 27 | g00341 | 27 | 0.11331153905155653 | 0.07906871677829405 | 2.9228495669366717e-06 | 8.179370908376969e-07 | 2.695049641888366e-06 |
| 28 | g00343 | 28 | 0.11807679264881143 | 0.1315313926926662 | 2.5217480608148412e-06 | 1.0361436716471254e-06 | 2.3295790579090055e-06 |
| 29 | g00345 | 29 | 0.12176773656287049 | 0.11870563983373972 | 4.8074406131329865e-06 | 9.218709337933544e-07 | 4.714127258534635e-06 |
| 30 | g00350 | 30 | 0.10366619977266045 | 0.1251031767153492 | 3.4006573578233064e-06 | 1.1993620631728308e-06 | 2.743863423702852e-06 |
| 31 | g00366 | 31 | 0.12035019990646215 | 0.13195253567099585 | 4.4296902548713755e-06 | 9.648901003804721e-07 | 3.7219547021519746e-06 |
| 32 | g00367 | 32 | 0.09186187937247084 | 0.12583480623289106 | 2.3414436731941015e-06 | 1.1360080707296419e-06 | 5.28002941286213e-06 |
| 33 | g00372 | 33 | 0.12904337783967004 | 0.13316309897226972 | 4.637548780324155e-06 | 1.0814418820381567e-06 | 3.3199882114659207e-06 |
| 34 | g00378 | 34 | 0.10317824497734915 | 0.09434707146498629 | 3.352400419916654e-06 | 1.0540377292586364e-06 | 2.3010558641471998e-06 |
| 35 | g00384 | 35 | 0.11942808742829539 | 0.053437336340637846 | 3.4736638347151823e-06 | 1.082913822970786e-06 | 2.8053890717622082e-06 |
| 36 | g00398 | 36 | 0.11051682734435822 | 0.14339258618930337 | 3.0010376613981655e-06 | 1.1138355060705296e-06 | 2.4349270293689797e-06 |
| 37 | g00410 | 37 | 0.14002293598272195 | 0.12101424705104835 | 2.7378389729566235e-06 | 8.214830188303249e-07 | 2.222879876429032e-06 |
| 38 | g00435 | 38 | 0.11111974367750643 | 0.1458153832782482 | 4.171057026049685e-06 | 1.1753025490068856e-06 | 4.063641630198401e-06 |
| 39 | g00444 | 39 | 0.1178092894366452 | 0.1228012602383361 | 3.996885383858213e-06 | 1.4122681066515404e-06 | 2.1978725401894322e-06 |
| 40 | g00465 | 40 | 0.12459865609878759 | 0.14095416990218151 | 4.315806639225765e-06 | 9.840983271598137e-07 | 4.445172087342771e-06 |
| 41 | g00467 | 41 | 0.10110400661649763 | 0.13420374656432063 | 5.485436495516929e-06 | 1.0115750069841616e-06 | 5.031982606059949e-06 |
| 42 | g00479 | 42 | 0.12602040405647072 | 0.11064775582052924 | 4.602528350442096e-06 | 1.0086733958221627e-06 | 2.4417834957560714e-06 |
| 43 | g00501 | 43 | 0.13790811783146645 | 0.0856440631240625 | 3.95374904323597e-06 | 9.956855493031633e-07 | 4.424308803408772e-06 |

## Finalized workflow design

The lead approved all 43 candidates, the existing 0101-01-01 accelerated-CN restarts, 100 years final CNP, 165-year transient, all six 9-year treatments through 2024, and aggregate SPRUCE diagnostics. Setup-only and production configs, the exact sample matrix, and a source-restart map are in `../../tests/experiments/SPRMOSS_PHYS512_LOWMOSS_FULLTREAT43_20261130/`.

Expected model-date endpoints: final-spinup restart `0201-01-01`; transient restart/end `2015-01-01`; treatments end `2024-01-01`. The treatment set is TAMB, T0.00, T2.25, T4.50, T6.75, T9.00. T0.00 remains the member-specific hourly soil-heating reference for warmed treatments. The hourly controller is placed on its dedicated history tape by OLMT. Use `tstep=1`, and verify final-phase `spinup_state=0`, `dtime=3600`, `ATM_NCPL=LND_NCPL=24`, plus each generated member parameter/restart before launch.

The 43-member matrix maps local g00001–g00043 to source sample rows and parameter values in this manifest. Preserve the limitation that none of the candidates passes the all-four-PFT alive criterion on both hollow and hummock.

## Resources and paths

Pathfinder `hpcl-cli185` has 20 nodes × 128 CPUs. The proposed per-phase concurrency is 43 one-rank members (`nsamples=43`, `np_ensemble=43`); calendar completion time is not estimated from the prior AD wrapper timings. Use the production unique prefix `SPRMOSS_LOWMOSS_CH4FIX_FULL43_20261130` with run root `/scratch/hpcl-cli185/zdr/e3sm_run` and case root `/scratch/hpcl-cli185/zdr/e3sm_cases`.

## Explicit pre-launch blockers

1. OLMT maps `finidat_root` to `root/gNNNNN`, where NNNNN is the local subset member index. The source candidate IDs are noncontiguous. Before setup, an authorized action must create the reserved alias root `/scratch/hpcl-cli185/zdr/e3sm_run/UQ/selected_restarts/SPRMOSS_LOWMOSS_CH4FIX_FULL43_20261130` with g00001–g00043 each linking to its mapped source restart. No aliases or remote files were created in this stage.
2. Per the lead decision, both configs disable the aggregate diagnostics hook. Existing SPRUCE diagnostic code expects flat `<runroot>/<case>_T0.00/run` outputs, while OLMT ensemble output is nested under `<runroot>/UQ/ensembles/<case>/gNNNNN`. All requested history fields and the hourly T0.00 controller output remain enabled; generate ensemble-aware reports after completion.
3. Local `ConfigParser` and sample static checks passed. The local OLMT parser import is unavailable because `netCDF4` is not installed; `elm_olmt.py` was not run because it may create cases or submit work. Effective-case checks must occur later in an authorized Pathfinder preflight.
