# US-Ivo hybrid forcing QA

Independent QA of the read-only inputs in the sibling `forcing_hybrid/` directory and the BASE archive `../forcing_preflight/AMF_US-Ivo_BASE-BADM_4-5.zip`. Run `python qa_forcing.py` with `netCDF4`, `numpy`, `pandas`, and `matplotlib` available to regenerate the outputs here.

## Findings

- **PASS:** packed output has 26,280 `int16` records for all seven forcing fields, with scale and offset and no packed fill codes. Independently decoded values differ from `hybrid_audit.nc` by no more than half the variable scale factor. See `packed_quantization.csv` and `quantization_errors.png`.
- **PASS:** DTIME is exactly the sequence of hourly centers for Jan 1, 2004 through Dec 31, 2006 in `days since 2004-01-01`, calendar `noleap`; coordinates are 68.25 N, 155.75 W. `ZBOT=10 m` is present but **unverified fallback**, because source BIFVARINFO lacks measurement height.
- **PASS:** model variables and units are TBOT (K), QBOT (kg/kg), WIND (m/s), PSRF (Pa), FSDS/FLDS (W/m2), and PRECTmms (kg/m2/s); all decoded values are finite, with source flags limited to BASE/GSWP3 and physically bounded ranges. Units are semantically equivalent to the CF-style spellings in `ranges.csv`.
- **PASS:** independently re-aggregated BASE precipitation is 691.5 mm and matches the hybrid BASE-sourced component to floating precision. GSWP3 contributes 14.0024 mm during fill hours, for a hybrid total of 705.5024 mm. Hourly precipitation is nonnegative. Precipitation hours were reconstructed from complete half-hour pairs and integrated as rate × 3600 s.
- **QA finding:** the largest fill spans occur in 2004: TBOT/QBOT/PSRF have a 930-hour GSWP3 span from Jul 19 12:00 through Aug 27 05:00 UTC; WIND/FSDS/FLDS/PRECTmms have an 802-hour span from Jul 24 20:00 through Aug 27 05:00 UTC. 2006 August and all edge coverage are visible in monthly fractions and the outage figure; consult the complete per-variable monthly table for exact fractions.
- The hourly BASE reconstruction shifts local-standard `TIMESTAMP_START` by +9 h, per BIF `UTC_OFFSET=-9`, requiring both half-hour records for state/radiation averages and precipitation sums. Diurnal profiles use UTC hour; monthly profiles use UTC timestamps and compare independently aggregated BASE, reconstructed bias-corrected GSWP3, and hybrid, especially for FSDS. Outage figure shows filled hourly values in orange.

## Outputs

- `full_period_daily.png`: seven-variable daily means with majority source coloring (blue BASE, orange GSWP3).
- `outage_windows.png`: hourly detail for July-August 2004 and August 2006; orange points are GSWP3 fill hours.
- `monthly_fill_heatmap.png`: source fill fractions by variable, year, and month.
- `phase_checks.png`, `phase_profiles.csv`: UTC diurnal and monthly FSDS and TBOT comparisons for reconstructed BASE and hybrid.
- `quantization_errors.png`, `packed_quantization.csv`: packed-minus-audit error against ± half-scale limits.
- `monthly_source_fraction.csv`, `longest_fill_runs.csv`, `ranges.csv`, `qa_results.json`: inspectable numeric results.

The phase comparison intentionally distinguishes directly reconstructed BASE from the final hybrid. GSWP3 values form the filled portions; no source transition is treated as observed data. Inputs, configurations, cases, and model files were not modified, and no model was launched.
