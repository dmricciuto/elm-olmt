# US-Ivo hybrid forcing, 2004–2006

## Outputs

- `all_hourly.nc`: CPL_BYPASS style 1-cell hourly forcing. Model variables are packed `int16` with `scale_factor` and `add_offset`; time is UTC, noleap, with hour-center values for 2004-01-01 through 2006-12-31 (26,280 records).
- `hybrid_audit.nc`: unpacked forcing plus per-variable `_source` flags (`0=BASE`, `1=GSWP3`).
- `validation.json`: coverage, ranges, source/fill counts, bias adjustments, and precipitation totals.
- `gswp3_cell_2004_2006.csv`: extracted 3-hour source cell series and both source time coordinates.

## Provenance

BASE source: supplied `AMF_US-Ivo_BASE-BADM_4-5.zip` staged at `../forcing_preflight/AMF_US-Ivo_BASE-BADM_4-5.zip`, member `AMF_US-Ivo_BASE_HH_4-5.csv`; the accompanying BIF XLSX reports `UTC_OFFSET=-9`. The BASE half-hourly `TIMESTAMP_START` clock is shifted by +9 hours to UTC before hourly aggregation and joining. Adjacent years are read to retain UTC boundary hours. The product omits February 29 consistently.

GSWP3 source root (read-only Pathfinder): `/projects/hpcl-cli185/world-shared/e3sm/inputdata/atm/datm7/atm_forcing.datm7.GSWP3.0.5d.v2.c180716`. Only the original monthly grids in `Precip3Hrly`, `Solar3Hrly`, and `TPHWL3Hrly` were read, for 2004-01 through 2006-12; every extraction used zero-based cell `[316,408]`, center 68.25 N, 204.25 E (= -155.75 E). The exact cell series was extracted using `extract_gswp3_cell.py` and the remote OLMT_pf Python interpreter. Source streams retain their different time semantics: precipitation and state files have 3-hour center timestamps at :30, while solar has interval-start timestamps at :00.

## Transformations

BASE state, radiation, and wind observations are averaged from half-hour to hourly only when both half-hours are present; precipitation is summed only when both half-hours are present, then divided by 3600 to `kg m-2 s-1`. Missing values and out-of-range observations are rejected before aggregation. Small measured negative nighttime `SW_IN` values (down to -50 W m-2) are accepted then clipped to 0; RH values through 105% are accepted then clipped to 100%. Other observed values within documented bounds are preserved. GSWP3 state variables (`TBOT`, `PSRF`, `WIND`, `FLDS`) are linearly interpolated in time to UTC hour centers; solar is held constant from each 3-hour interval start; precipitation is held as a 3-hour interval rate and is never linearly interpolated. Bias correction uses the paired valid overlap: additive mean difference for temperature, pressure, wind, shortwave, and longwave; multiplicative ratio of overlap precipitation totals for precipitation. Corrected radiation, wind, and precipitation are constrained nonnegative. `QBOT` is calculated from BASE temperature, pressure, and RH where all are available; elsewhere the GSWP3 QBOT series is used. RH is retained only in the audit calculation and is not a model forcing field.

The supplied BASE archive lacks BIFVARINFO measurement-height metadata. `ZBOT` is set to 10 m, the default in `metdata_tools/site/write_elm_met.py`; this ancillary height is an explicit fallback, not a measured US-Ivo tower height. Confirm it before production use if the receiving case depends on sensor height.

## Validation and integrity

The builder checks exact noleap coverage, finite values, physical ranges, and packed int16 encoding with scale and offset attributes. It reports BASE/GSWP3 fill fractions and BASE-observed plus GSWP3-filled precipitation totals in `validation.json`. SHA-256 values for the archive, extraction, output NetCDF, and audit NetCDF are listed in `checksums.sha256`. `extract_gswp3_cell.py` contains the source directory and variable mapping for reproducing the extraction; the extracted CSV is the checksummed extraction artifact.

Rebuild with:

```sh
python3 build_hybrid.py
```
