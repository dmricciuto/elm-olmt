#!/usr/bin/env python3
"""Summarize external and internal water fluxes from daily SPRUCE history."""

from __future__ import annotations

import argparse
from pathlib import Path

from netCDF4 import Dataset, num2date
import numpy as np


SECONDS_PER_DAY = 86400.0
TOPOUNITS = {"fen": 1, "hollow": 2, "hummock": 3}
VARIABLES = (
    "QDRAI", "QOVER", "QH2OSFC", "QFLX_LAT_AQU",
    "QFLX_SURF_INPUT", "QFROM_UPHILL", "QTO_DOWNHILL",
)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", type=Path, required=True)
    args = parser.parse_args()

    chunks = {name: [] for name in VARIABLES}
    dates = []
    metadata = None
    for path in sorted(args.run_dir.glob("*.elm.h3.*.nc")):
        with Dataset(path) as dataset:
            time = dataset["time"]
            dates.extend(num2date(
                time[:], time.units,
                calendar=getattr(time, "calendar", "noleap"),
                only_use_cftime_datetimes=True,
            ))
            for name in VARIABLES:
                chunks[name].append(np.ma.filled(dataset[name][:], np.nan))
            if metadata is None:
                metadata = {
                    "topounit": np.asarray(dataset["cols1d_topounit"][:], dtype=int),
                    "active": np.asarray(dataset["cols1d_active"][:], dtype=int),
                    "weight": np.asarray(dataset["cols1d_wtgcell"][:], dtype=float),
                }
    dates = np.asarray(dates, dtype=object)
    data = {name: np.concatenate(values, axis=0) * SECONDS_PER_DAY
            for name, values in chunks.items()}
    candidate_years = sorted({date.year for date in dates})
    years = [
        year for year in candidate_years
        if np.count_nonzero([date.year == year for date in dates]) >= 360
    ]

    def annual_mean(series: np.ndarray) -> tuple[float, float, float]:
        annual = np.asarray([
            np.nansum(series[np.asarray([date.year == year for date in dates])])
            for year in years
        ])
        return float(np.nanmean(annual)), float(np.nanmin(annual)), float(np.nanmax(annual))

    rows = []
    for label, topounit in (*TOPOUNITS.items(), ("gridcell", None)):
        if topounit is None:
            selected = (metadata["active"] == 1) & (metadata["weight"] > 0.0)
            weight = metadata["weight"][selected]
            weight = weight / weight.sum()
        else:
            selected = (
                (metadata["active"] == 1)
                & (metadata["topounit"] == topounit)
                & (metadata["weight"] > 0.0)
            )
            weight = metadata["weight"][selected]
            weight = weight / weight.sum()
        series = {
            name: np.nansum(data[name][:, selected] * weight[None, :], axis=1)
            for name in VARIABLES
        }
        external = series["QDRAI"] + series["QOVER"] + series["QH2OSFC"]
        row = {"series": label}
        for name, values in (*series.items(), ("external_total", external)):
            mean, minimum, maximum = annual_mean(values)
            row[f"{name}_mean_mm_yr"] = mean
            row[f"{name}_min_mm_yr"] = minimum
            row[f"{name}_max_mm_yr"] = maximum
        rows.append(row)
    for row in rows:
        print(row)


if __name__ == "__main__":
    main()
