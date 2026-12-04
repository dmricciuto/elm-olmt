# SPRUCE 100-year AD + 10-year final-spinup assessment

## Experiment

- Case prefix: `SPRACRONOSHADE100_20260928`
- Requested duration: 100 years AD + 10 years final spinup
- Executed duration: 108 years AD + 18 years final spinup because full nine-year forcing cycles were required
- Configuration: prescribed SPRUCE acrotelm depths, JULES peat hydraulics, no boardwalk shading, fen snow-retention fraction 0.2
- Biogeochemistry: Microbe + revised methane, vertical aqueous transport on, lateral aqueous solute exchange off
- Diagnostic period: final-spinup years 10–18 (one complete 2015–2023 forcing cycle)

## Main findings

1. The peat mass target is reproduced well. The modeled bog stock to 2.25 m is 193.7 kg C m-2, within the McFarlane et al. estimate of 176 ± 40 kg C m-2.
2. Productivity and HR remain low relative to the ambient budget data. Final-three-year NPP is 185.9 versus an observed ambient mean of 294.9 g C m-2 yr-1; HR is 149.0 versus 336.8 g C m-2 yr-1.
3. Water-table variation is retained. Correct CPL-bypass forcing-year alignment gives R2=0.66 and RMSE=7.0 cm. The model follows the timing of the 2021 drought but underestimates its maximum drawdown and is generally about 3 cm too dry.
4. Methane accounting closes: production 9.75 minus oxidation 0.64 equals surface flux 9.10 g C m-2 yr-1. Production is below the working 20–25 g C m-2 yr-1 target.
5. Deep DOC remains far too low. Acetate is too high near the surface and low-to-mixed at depth. Deep CH4 concentration is approximately in the observed range, but near-surface CH4 is low.
6. The hollow retains much less mineral N than the hummock (6.15 versus 14.74 g N m-2), although the bulk N limitation scalar is similar. Lateral solute exchange was not enabled in this experiment.

## Hydrology

| Metric | Fen | Hollow | Hummock | Grid/bog mean |
|---|---:|---:|---:|---:|
| Thawed Apr–Nov WT height (cm) | -9.4 | -9.2 | -24.4 | — |
| Mean annual low WT height (cm) | -12.5 | -16.9 | -31.7 | — |
| Deepest simulated seasonal WT height (cm) | -28.1 | -33.2 | -47.9 | — |
| Prescribed acrotelm depth (m) | 0.25 | 0.30 | 0.45 | — |
| Deep drainage (mm yr-1) | 20.8 | 49.9 | 51.7 | 38.3 grid |
| Surface-water export (mm yr-1) | 445.0 | 0.0 | 0.0 | 187.6 grid |
| Net lateral water transfer (mm yr-1; positive inward) | +229.3 | -90.3 | -206.7 | conservative |

Raw forcing averages 542.9 mm yr-1 rain and 113.0 mm yr-1 snow. Grid runoff is 225.9 mm yr-1. The fen receives only 20% of its snowfall, as configured.

Water-table climatology gives model/observed means of -8.4/-5.5 cm, bias -2.9 cm, RMSE 4.0 cm, and R2=0.77. Exact 2015–2023 forcing-year alignment gives means of -10.3/-7.0 cm, bias -3.3 cm, RMSE 7.0 cm, and R2=0.66. The 2021 drought timing is captured, but the observed minimum near -50 cm reaches only about -33 cm in ELM.

The CPL-bypass phase is not sequential in model-year order. For the 2015–2023 forcing cycle, ELM maps model years 1–9 (and 10–18) to 2021, 2022, 2023, 2015, 2016, 2017, 2018, 2019, and 2020. Diagnostics must reproduce this 1850-alignment rule.

## Productivity and respiration

| Metric | Model, final 3 years | Ambient observations | Model/obs |
|---|---:|---:|---:|
| Tree AGNPP | 41.3 | 80.7 | 0.51 |
| Shrub AGNPP | 16.5 | 76.7 | 0.21 |
| Woody BGNPP | 40.1 | 10.2 | 3.94 |
| Moss NPP | 85.6 | 129.6 | 0.66 |
| Total NPP | 185.9 | 294.9 | 0.63 |
| HR | 149.0 | 336.8 | 0.44 |

Nine-year means are GPP 967.1, NPP 200.0, AGNPP 94.4, BGNPP 94.7, and HR 162.1 g C m-2 yr-1. Mean vegetation C is 1061 g C m-2 (709 hollow; 1243 hummock). Mean FPG is 0.80 and FPG_P is 1.0, indicating moderate N limitation and no P limitation.

## Methane

| Metric | Bog mean (g C m-2 yr-1) | Hollow | Hummock |
|---|---:|---:|---:|
| Production | 9.75 | 11.60 | 8.80 |
| Oxidation | 0.64 | 1.90 | approximately 0 |
| Net surface flux | 9.10 | 9.70 | 8.80 |
| Diffusive surface transport | 2.98 | 2.35 | 3.30 |
| Ebullition | 6.13 | 7.35 | 5.50 |
| Plant transport | 0 | 0 | 0 |

Production is effectively 100% acetoclastic in this configuration; the hydrogenotrophic diagnostic is zero. The absence of plant transport and essentially zero hummock oxidation remain structural concerns.

## Porewater profiles

- DOC: 32.0 g C m-3 at 0.12 m, 4.34 at 1.04 m, and 0.33 at 1.73 m. Observations are roughly 85–100 near 0.1–0.15 m, 59–61 near 1 m, and about 45–48 at 1.5–2 m.
- Acetate: 0.163 mmol L-1 at 0.12 m, much higher than the near-surface observations (roughly 0.013–0.026). The modeled value is about 0.04 mmol L-1 from 0.6–1.7 m, within part of the highly variable observational range but below several deep observations.
- CH4: 0.13 mmol L-1 at 0.21 m, 0.74 at 0.62 m, and 0.86 below 1 m. The deep profile is near or somewhat above the observational central range; the near-surface concentration is low.

## Peat and radiocarbon

- Peat C stock to 2.25 m: 187.1 kg C m-2 in the hollow, 197.1 in the hummock, and 193.7 for the bog mean.
- The density profile follows the hydrologic target closely through 1.7 m and lies broadly within the observed spread.
- The radiocarbon profile is too young below about 0.5 m: model-minus-observed Delta14C is +48 permil at 0.5 m and about +85 to +89 permil at 1.0–1.5 m.
- Surface Delta14C cannot be compared literally because this final-spinup experiment did not include historical bomb-14C forcing.

## Nitrogen budget

Bog means in g N m-2 yr-1:

| Flux | Value |
|---|---:|
| Deposition to mineral N | 0.285 |
| Deposition directly to plant N pool | 0.255 |
| Fixation to mineral N | 0.643 |
| Gross mineralization | 4.225 |
| Immobilization | 4.758 |
| Net mineralization | -0.533 |
| Plant uptake | 3.186 |
| Nitrification | 1.677 |
| Denitrification | 0.738 |
| Nitrate leaching | 0.172 |
| Lateral NH4/NO3 transfer | 0 / 0 |

External inputs are 1.183 g N m-2 yr-1 and diagnosed gaseous plus leaching losses are 0.910, leaving 0.273 for ecosystem accumulation. Diagnosed ecosystem N increased by about 0.257 g N m-2 yr-1 over years 10–18, so the external budget closes closely.

## Files

- `full_metric_summary.csv`: machine-readable means, interannual variability, minima, and maxima
- `hollow_water_table_vs_obs_climatology.png`: climatological WT comparison
- `hollow_water_table_vs_obs_forcing_aligned.png`: direct 2015–2023 comparison
- `pft_npp_diagnostics.png`: annual PFT NPP
- `porewater_dom_acetate_ch4_profiles.png`: porewater profiles
- `peat_density_profile.png`: modeled density, hydrologic target, and McFarlane data
- `c14_profile.png`: modeled and observed radiocarbon profile
