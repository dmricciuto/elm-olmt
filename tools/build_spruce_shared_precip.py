#!/usr/bin/env python3
"""Make plot-specific SPRUCE forcing files with one shared precipitation stream.

The growing-season priority is EM1 -> raw plot 06 -> raw plot 07 -> the
already gap-filled plot 06 forcing. November-April uses that same existing
plot 06 forcing, which includes the original Daymet winter correction.
All other meteorological variables remain unchanged in each plot's file.
"""

from __future__ import annotations

import argparse
import shutil
from pathlib import Path

from netCDF4 import Dataset
import numpy as np
import pandas as pd


PLOT_NAMES = {
    "04": "T4.50eCO2", "06": "T0.00", "07": "TAMB", "08": "T6.75",
    "10": "T9.00eCO2", "11": "T2.25eCO2", "13": "T4.50",
    "16": "T6.75eCO2", "17": "T9.00", "19": "T0.00eCO2",
    "20": "T2.25",
}
SOURCE_NAMES = {
    0: "EM1 raw gauge", 1: "plot 06 raw", 2: "plot 07 raw",
    3: "plot 06 existing processed (all raw sources missing)",
    4: "plot 06 existing processed (November-April)",
}
STEP_SECONDS = 1800.0
SHIFT_STEPS = 10  # Existing SPRUCE forcing generator uses time_offset=-5 hours.
EXPECTED_STEPS = 9 * 365 * 48


def source_array(path: Path, value_column: str, size: int, skiprows=None) -> np.ndarray:
    data = pd.read_csv(path, usecols=["TIMESTAMP", value_column],
                       skiprows=skiprows, low_memory=False)
    timestamp = pd.to_datetime(data["TIMESTAMP"], format="mixed", errors="coerce")
    value = pd.to_numeric(data[value_column], errors="coerce")
    valid_time = (timestamp.notna() & timestamp.dt.year.between(2015, 2023)
                  & ~((timestamp.dt.month == 2) & (timestamp.dt.day == 29)))
    timestamp = timestamp[valid_time]
    value = value[valid_time]
    if not timestamp.dt.minute.isin([0, 30]).all() or not (timestamp.dt.second == 0).all():
        raise ValueError(f"Non-half-hour timestamp in {path}")
    index = ((timestamp.dt.year - 2015) * 365 * 48
             + (timestamp.dt.dayofyear - 1
                - (timestamp.dt.is_leap_year & (timestamp.dt.month > 2)).astype(int)) * 48
             + timestamp.dt.hour * 2 + timestamp.dt.minute // 30 + SHIFT_STEPS)
    frame = pd.DataFrame({"index": index.to_numpy(dtype=int),
                          "value": value.to_numpy(dtype=float)})
    frame = frame[frame["index"].between(0, size - 1)]
    frame = frame[np.isfinite(frame["value"]) & (frame["value"] >= 0)]
    if (frame.groupby("index")["value"].nunique() > 1).any():
        raise ValueError(f"Conflicting duplicate precipitation values in {path}")
    frame = frame.drop_duplicates("index")
    result = np.full(size, np.nan, dtype=np.float64)
    result[frame["index"].to_numpy(dtype=int)] = frame["value"].to_numpy()
    return result


def forcing_dates(size: int) -> pd.DatetimeIndex:
    dates = pd.date_range("2015-01-01", "2024-01-01", freq="30min", inclusive="left")
    dates = dates[~((dates.month == 2) & (dates.day == 29))]
    if len(dates) != size:
        raise ValueError("Unexpected noleap forcing length")
    return dates + pd.Timedelta(minutes=15)


def read_baseline(path: Path) -> tuple[np.ndarray, np.ndarray]:
    with Dataset(path) as ds:
        rate = np.ma.filled(ds["PRECTmms"][0, :], np.nan).astype(np.float64)
        time = np.asarray(ds["DTIME"][:], dtype=np.float64)
        if ds["PRECTmms"].dtype != np.dtype("int16"):
            raise ValueError("CPL_BYPASS precipitation must be packed int16")
        if ds["PRECTmms"].units != "kg/m2/s":
            raise ValueError("Unexpected precipitation units")
    if len(rate) != EXPECTED_STEPS or not np.isfinite(rate).all() or (rate < 0).any():
        raise ValueError("Invalid existing plot 06 precipitation forcing")
    if not np.allclose(np.diff(time), 1 / 48, atol=2e-7):
        raise ValueError("Unexpected forcing time spacing")
    return rate, time


def build_shared(input_root: Path) -> tuple[np.ndarray, np.ndarray, pd.DatetimeIndex]:
    baseline_rate, time = read_baseline(
        input_root / "2024_version_noleap/plot06/all_hourly.nc")
    size = len(time)
    em = source_array(input_root / "ftp_em1/EM_2015-2023_L1.csv",
                      "Rain_mm_Tot", size, skiprows=[1, 2])
    plot6 = source_array(input_root / "2024_version/WEW PLOT_06_Complete_Environ.csv",
                         "PREC_6", size)
    plot7 = source_array(input_root / "2024_version/WEW PLOT_07_Complete_Environ.csv",
                         "PREC_6", size)
    dates = forcing_dates(size)
    local_dates = dates - pd.Timedelta(hours=5)
    growing = np.isin(local_dates.month, np.arange(5, 11))

    shared_mm = baseline_rate * STEP_SECONDS
    source = np.full(size, 4, dtype=np.int8)
    source[growing] = 3
    for code, raw in ((2, plot7), (1, plot6), (0, em)):
        take = growing & np.isfinite(raw)
        shared_mm[take] = raw[take]
        source[take] = code
    if not np.isfinite(shared_mm).all() or (shared_mm < 0).any():
        raise ValueError("Shared precipitation contains missing/negative values")
    return shared_mm / STEP_SECONDS, source, dates


def write_forcing(original: Path, destination: Path, rate: np.ndarray,
                  time: np.ndarray, scale: float, offset: float) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(original, destination)
    with Dataset(destination, "r+") as ds:
        if not np.array_equal(np.asarray(ds["DTIME"][:]), time):
            raise ValueError(f"Time axis differs in {original}")
        variable = ds["PRECTmms"]
        if variable.dtype != np.dtype("int16") or variable.shape != (1, len(rate)):
            raise ValueError(f"Unexpected PRECTmms layout in {original}")
        variable.setncattr("scale_factor", scale)
        variable.setncattr("add_offset", offset)
        variable[0, :] = rate
        variable.setncattr("shared_precipitation", "EM1, plot 06, plot 07; see provenance file")
        ds.shared_precipitation_source = (
            "May-Oct: EM1 > raw plot 06 > raw plot 07 > existing processed plot 06; "
            "Nov-Apr: existing processed plot 06")
        ds.shared_precipitation_time_alignment = (
            "Fixed UTC-5 offset from local source timestamps; noleap calendar")
    with Dataset(destination) as ds:
        reconstructed = np.ma.filled(ds["PRECTmms"][0, :], np.nan)
        if not np.isfinite(reconstructed).all():
            raise ValueError(f"Invalid packed precipitation in {destination}")
        if np.max(np.abs(reconstructed - rate)) > scale:
            raise ValueError(f"Packed precipitation differs from source in {destination}")
    with Dataset(original) as before, Dataset(destination) as after:
        for name in before.variables:
            if name == "PRECTmms":
                continue
            old, new = before[name], after[name]
            old.set_auto_maskandscale(False)
            new.set_auto_maskandscale(False)
            if not np.array_equal(old[:], new[:]):
                raise AssertionError(f"Non-precipitation field changed: {destination}: {name}")


def write_provenance(destination: Path, time: np.ndarray,
                     source: np.ndarray, dates: pd.DatetimeIndex,
                     rate: np.ndarray) -> None:
    with Dataset(destination / "shared_precip_source_flag.nc", "w", format="NETCDF4") as ds:
        ds.createDimension("DTIME", len(time))
        t = ds.createVariable("DTIME", "f8", ("DTIME",))
        t[:] = time
        t.units = "days since 2015-01-01 00:00:00"
        t.calendar = "noleap"
        v = ds.createVariable("source_flag", "i1", ("DTIME",))
        v[:] = source
        v.flag_values = np.array(list(SOURCE_NAMES), dtype=np.int8)
        v.flag_meanings = "; ".join(f"{k}={name}" for k, name in SOURCE_NAMES.items())
    frame = pd.DataFrame({"year": dates.year, "source": source,
                          "precip_mm": rate * STEP_SECONDS,
                          "growing_season": np.isin((dates - pd.Timedelta(hours=5)).month,
                                                   np.arange(5, 11))})
    table = frame.groupby(["year", "growing_season", "source"]).agg(
        intervals=("source", "size"), precip_mm=("precip_mm", "sum")).reset_index()
    table["source_name"] = table["source"].map(SOURCE_NAMES)
    table.to_csv(destination / "source_contributions.csv", index=False,
                 float_format="%.4f")
    season = frame[frame["growing_season"]].groupby("year")["precip_mm"].sum()
    season.rename("shared_precip_mm").to_csv(
        destination / "shared_precip_may_oct_2015_2023.csv",
        float_format="%.4f")


def write_readme(destination: Path) -> None:
    (destination / "README.md").write_text(
        "# SPRUCE shared-precipitation forcing, 2015–2023\n\n"
        "All 11 `plotXX/all_hourly.nc` files have identical `PRECTmms` arrays. "
        "Other variables retain the values in `2024_version_noleap`. "
        "The files retain CPL_BYPASS-compatible packed int16 meteorology.\n\n"
        "## Sources and priority\n\n"
        "For May–October (local fixed UTC−5): EM1 `Rain_mm_Tot` → raw plot 06 "
        "`PREC_6` → raw plot 07 `PREC_6` → existing processed plot 06 forcing. "
        "For November–April, all plots use existing processed plot 06 forcing "
        "because the EM1 rain gauge does not measure winter precipitation "
        "reliably. The existing processed forcing includes the prior Daymet "
        "winter correction. Missing raw intervals are never interpreted as zero.\n\n"
        "The historical EM1 source is `ftp://sprucedata.ornl.gov/EM_2015-2023_L1.csv`, "
        "stored locally at `inputdata/SPRUCE_data/ftp_em1/EM_2015-2023_L1.csv`. "
        "The raw plot files are `2024_version/WEW PLOT_06_Complete_Environ.csv` "
        "and `2024_version/WEW PLOT_07_Complete_Environ.csv`. "
        "The `DataFiles/EM_Table1.dat` live copy contains only 2026 records.\n\n"
        "All raw timestamps are aligned to the forcing's noleap time axis using "
        "the original generator's fixed five-hour shift. Leap days are omitted. "
        "`shared_precip_source_flag.nc` records the source for every half-hour: "
        "0=EM1, 1=raw plot 06, 2=raw plot 07, 3=processed plot 06 after all "
        "raw sources missing, 4=processed plot 06 in November–April.\n\n"
        "`source_contributions.csv` reports interval counts and precipitation "
        "by source and season. `shared_precip_may_oct_2015_2023.csv` reports "
        "growing-season totals from the written packed files.\n\n"
        "To use with OLMT, set each treatment's `metdir` to this dataset's "
        "matching `plotXX` directory. For example, T0 uses `plot06`, "
        "T6.75 uses `plot08`, and T9 uses `plot17`. "
        "The treatment-specific temperature, humidity, and radiation remain "
        "in their respective plot files.\n\n"
        "Regenerate with `python3 elm-olmt/tools/build_spruce_shared_precip.py` "
        "from `/Users/zdr/models`, using a new or empty output directory. "
        "No FTP credentials are stored in this dataset or script.\n",
        encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-root", type=Path,
                        default=Path("inputdata/SPRUCE_data"))
    parser.add_argument("--output-dir", type=Path, default=None)
    args = parser.parse_args()
    input_root = args.input_root.resolve()
    original_dir = input_root / "2024_version_noleap"
    output_dir = (args.output_dir or
                  input_root / "2024_version_noleap_shared_precip_em1_p06_p07").resolve()
    if output_dir == original_dir.resolve():
        raise ValueError("Output must differ from source forcing directory")
    if output_dir.exists() and any(output_dir.iterdir()):
        raise FileExistsError(f"Output directory is not empty: {output_dir}")
    rate, source, dates = build_shared(input_root)
    _, time = read_baseline(original_dir / "plot06/all_hourly.nc")
    # One encoding for every plot guarantees identical packed int16 values.
    upper = float(rate.max()) * 1.02
    scale = upper / 65534
    offset = upper / 2
    for plot, name in PLOT_NAMES.items():
        original = original_dir / f"plot{plot}/all_hourly.nc"
        if not original.is_file():
            raise FileNotFoundError(original)
        target = output_dir / f"plot{plot}/all_hourly.nc"
        write_forcing(original, target, rate, time, scale, offset)
        print(f"Wrote {name}: {target}")
    with Dataset(output_dir / "plot06/all_hourly.nc") as ds:
        written_rate = np.asarray(ds["PRECTmms"][0, :], dtype=np.float64)
    write_provenance(output_dir, time, source, dates, written_rate)
    write_readme(output_dir)
    # Compare physical and packed values across every plot after writing.
    packed_reference = None
    for plot in PLOT_NAMES:
        with Dataset(output_dir / f"plot{plot}/all_hourly.nc") as ds:
            variable = ds["PRECTmms"]
            variable.set_auto_maskandscale(False)
            packed = np.asarray(variable[0, :], dtype=np.int16)
            if packed_reference is None:
                packed_reference = packed
            elif not np.array_equal(packed_reference, packed):
                raise AssertionError(f"Precipitation differs in plot {plot}")
    print(f"Verified identical precipitation in {len(PLOT_NAMES)} packed forcing files")
    print("May-October source counts:",
          {SOURCE_NAMES[k]: int(np.sum((source == k) &
                                     np.isin((dates - pd.Timedelta(hours=5)).month,
                                             np.arange(5, 11))))
           for k in SOURCE_NAMES})


if __name__ == "__main__":
    main()
