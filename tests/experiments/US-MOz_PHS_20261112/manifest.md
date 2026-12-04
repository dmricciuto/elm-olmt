# US-MOz plant hydraulic stress comparison

## Design

Two independent FLUXNET Shuttle site workflows use the same BGC setup,
forcing, site metadata, parameters, and analysis period. The only intended
model difference is the runtime `use_hydrstress` namelist switch.

| ID | Role | PHS | Config | Expected stages |
| --- | --- | --- | --- | --- |
| `USMOZPHS_ON_20261112B` | treatment | PHS enabled with ELM `-hydrstress` build-namelist option | `usmoz_phs_on_historical.cfg` | 150-year accelerated spinup, 150-year final spinup, then 172-year transient 1850–2021 |
| `USMOZPHS_OFF_20261112B` | baseline | PHS off | `usmoz_phs_off_historical_extension.cfg` | Reuse the matching PHS-off 150+150-year spinup restart, then run 172-year transient 1850–2021 |

Spinup forcing-cycle rounding is disabled so each spinup phase is exactly
150 years. The BGC workflow uses CNP/RD/CTC, with OLMT's standard CN
accelerated-spinup phase. The requested transient is 1850–2021 (172 years),
and monthly comparisons use only the 2004–2021 observation period. Shuttle
meteorology exists for 2004–2021 and cycles over that span during the earlier
transient years. The PHS-on config uses the OLMT `plant_hydraulics` option,
which marks every generated compset so ELM receives its required
`-hydrstress` build-namelist option. Run directories and inputs are under
`/Users/zdr/models`.

## Provenance and inputs

- OLMT checkout: `/Users/zdr/models/elm-olmt`, commit
  `896b599b0caf994664ae874763220c65c17d1ae7`, dirty before this experiment.
- ELM checkout: `/Users/zdr/models/E3SM-Peatlands-Microbe` (symlink to
  `E3SM-Peatlands-reconstruct`), commit
  `dcc4faf5c28f19538e59456ad0a3c2296bef2c89`, dirty before this experiment.
- Machine/container: local Docker (`elmv3-shuttle:latest`).
- Site group: `fluxnet_shuttle`; site: US-MOz.
- Shuttle forcing and observation table:
  `/Users/zdr/models/inputdata/atm/datm7/CLM1PT_data/fluxnet_shttle/1x1pt_US-MOz_20261028/`.
- AmeriFlux product: `AMF_US-MOz_FLUXNET_2004-2021_v1.3_r1.zip`, DOI
  `10.17190/AMF/1854370`, SHA-256
  `a053a0cf1331bbcd4005829e678680ea8bcc8664ca1773e8bf70d78046fcb0cd`.
- Tower monthly data include NEE, GPP, latent heat, and sensible heat.

## Requested analysis

Compare monthly model NEE, GPP, ET, and FSH against the observation period
2004–2021. Model `EFLX_LH_TOT` and observed `LE_F_MDS` are latent heat fluxes
in W m-2; convert them to ET water equivalent for the ET panel using the same
latent heat constant and each month's actual number of days. Preserve the
original W m-2 series in the data table. NEE and GPP observations are in
g C m-2 d-1. Use only common observed months in paired summaries, while
retaining all monthly points in the plotted time series.

## Run and verification record

- The first PHS-off workflow (`USMOZPHS_OFF_20261112`) completed with a
  150-year accelerated spinup, 150-year final spinup, and an 18-year transient
  from 2004. It was launched before the historical-period correction and is
  retained only as setup/run evidence. Its final-spinup restart at 0151 is the
  source for the corrected PHS-off historical extension.
- The first PHS-on setup (`USMOZPHS_ON_20261112`) failed at build-namelist
  because setting `use_hydrstress` directly conflicts with ELM's
  `-hydrstress` option. No PHS-on model segment ran. The failed case is retained
  for provenance; the revised config uses the proper build-namelist setting.
- The first corrected PHS-on launch was rejected by CIME because `PHS` is not
  a registered alias suffix. No case directory or model segment was created.
  OLMT now strips that marker only for `create_newcase()` while retaining it
  for setup so `-hydrstress` is added. The retry uses the same unique prefix.
- OLMT code now accepts `[biogeochemistry] plant_hydraulics = true` and marks
  all generated phase compsets with `PHS`, allowing the existing ELMcase code
  to append `-hydrstress`. No ELM source code was changed.
- PHS-off accelerated spinup completed successfully. Its `lnd_in` has
  `spinup_state = 1`, `use_hydrstress = .false.`, `STOP_N = 150`, and the
  pinned US-MOz Shuttle path. ELM restart
  `USMOZPHS_OFF_20261112_US-MOz_ICB1850CNRDCTCBC_ad_spinup_phs_off.elm.r.0151-01-01-00000.nc`
  exists.
- PHS-off final-spinup effective `lnd_in` confirms `spinup_state = 0`,
  `use_hydrstress = .false.`, and links the accelerated-spinup restart above.
- Corrected PHS-off historical transient ran from the verified final
  restart. Its effective `lnd_in` has `spinup_state = 0`,
  `use_hydrstress = .false.`, `STOP_N = 172`, and `finidat` pointing to the
  final-spinup restart; its `RUN_STARTDATE` is 1850-01-01. The run completed
  successfully and wrote its final ELM restart dated 2022-01-01.
- Corrected PHS-on workflow is running. Its accelerated case effective
  `lnd_in` has `spinup_state = 1` and `use_hydrstress = .true.`. Its CIME XML
  carries the ELM build-namelist option `-hydrstress`.
- PHS-on accelerated spinup completed successfully and wrote its 0151 ELM
  restart. The dependent final-spinup effective `lnd_in` confirms
  `spinup_state = 0`, `use_hydrstress = .true.`, and links that restart.
- Corrected PHS-off historical transient completed successfully. Its final
  ELM restart is dated 2022-01-01, and OLMT produced all four requested
  2004–2021 diagnostic plots.
- PHS-on final spinup completed and its 0151 restart was linked to the
  historical transient. The PHS-on transient effective `lnd_in` confirms
  `spinup_state = 0`, `use_hydrstress = .true.`, `STOP_N = 172`, and
  `RUN_STARTDATE = 1850-01-01`; its CIME XML carries `-hydrstress`.
- The transient `surfdata.pftdyn.nc` is also byte-identical across PHS-on and
  PHS-off (`0a18d5777d9674a3c3351c75d04f41ff73eee08d7b3c7a7079fd903e9bc597a0`).
  PHS-on historical transient completed successfully and wrote its final ELM
  restart dated 2022-01-01. Both corrected transients therefore cover the full
  1850–2021 interval. The PHS-off extension starts from the PHS-off 150-year
  final-spinup restart; PHS-on ran its own matching 150-year accelerated and
  final spinups before the transient.
- The generated `domain.nc`, `surfdata.nc`, `clm_params.nc`, and
  `CNP_parameters.nc` are byte-identical across the PHS-off spinup,
  PHS-off historical extension, and PHS-on spinup setup. SHA-256 values:
  - `domain.nc`: `b393dc7dc514f71a736908a1ffdef8c9bfcf2b0972311539be7ab08564c023ee`
  - `surfdata.nc`: `6a45740b7097966bb18f17f07e3c6c6af9b65edf419161d50391aa81e6557a8c`
  - `clm_params.nc`: `3876806bdaf2c432dde41db748b139b962068f6c1b0a1c86324c60eaf91042e9`
  - `CNP_parameters.nc`: `fc9323002ef94ceeb480f1f9b97b1a876a29667f076197c3e1c49216b181357c`
- The model log emitted PIO warnings while trying PnetCDF for `surfdata.nc`;
  it explicitly retried successfully using NetCDF. No model error is present
  in the completed accelerated phase.

## Monthly observation comparison

Monthly model daily-history fluxes were aggregated with time-bound weighting
for January 2004–December 2021. The AmeriFlux FLUXNET-1F record has 206 common
valid months for NEE and GPP; it has 208 common months for ET and FSH. NEE and
GPP are reported as g C m-2 d-1. ET is latent heat converted with
2.45e6 J kg-1 and the Gregorian number of days per month; FSH is W m-2.

| Variable | PHS on mean | PHS off mean | On minus off | PHS on RMSE vs obs | PHS off RMSE vs obs | n |
|---|---:|---:|---:|---:|---:|---:|
| NEE (g C m-2 d-1) | -0.310 | -0.317 | +0.007 | 1.203 | 1.147 | 206 |
| GPP (g C m-2 d-1) | 3.189 | 3.395 | -0.205 | 1.883 | 1.573 | 206 |
| ET (mm month-1) | 50.970 | 51.784 | -0.814 | 16.833 | 15.165 | 208 |
| FSH (W m-2) | 46.352 | 45.685 | +0.667 | 22.966 | 20.132 | 208 |

Biases (model minus observations) were, for PHS on/off respectively: NEE
+0.765/+0.758 g C m-2 d-1; GPP -0.976/-0.771 g C m-2 d-1; ET
+3.620/+4.434 mm month-1; FSH +15.168/+14.500 W m-2. The paired on-minus-off
values are small for NEE, lower GPP and ET, and higher FSH with PHS enabled.
For this comparison period, the PHS-off simulation has lower RMSE than PHS-on
for all four variables. These are site-scale flux comparisons, not a broad
calibration assessment.

Artifacts in `analysis/`:
- `monthly_flux_comparison.png`: monthly model series and observations.
- `monthly_timeseries.csv`: monthly values for both simulations, observations,
  and on-minus-off differences.
- `monthly_metrics.csv`: sample counts, means, biases, RMSE, and correlations.
- `compare_usmoz_phs.py`: reproducible aggregation and plotting script.
