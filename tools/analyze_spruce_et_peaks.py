#!/usr/bin/env python3
"""Summarize growing-season ET peaks from daily SPRUCE PFT history."""

from __future__ import annotations

import argparse
import csv
from pathlib import Path

from netCDF4 import Dataset, num2date
import numpy as np


SECONDS_PER_DAY = 86400.0
PFT_MOSS = 18
TOPOUNITS = {"fen": 1, "hollow": 2, "hummock": 3}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--start-month", type=int, default=4)
    parser.add_argument("--end-month", type=int, default=11)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    arrays = {name: [] for name in ("QVEGT", "QVEGE", "QSOIL", "NPP", "GPP")}
    dates = []
    metadata = None
    files = sorted(args.run_dir.glob("*.elm.h3.*.nc"))
    if not files:
        raise RuntimeError(f"No h3 files in {args.run_dir}")
    for path in files:
        with Dataset(path) as dataset:
            time = dataset["time"]
            dates.extend(num2date(
                time[:], time.units,
                calendar=getattr(time, "calendar", "noleap"),
                only_use_cftime_datetimes=True,
            ))
            for name in arrays:
                arrays[name].append(np.ma.filled(dataset[name][:], np.nan))
            if metadata is None:
                metadata = {
                    "topounit": np.asarray(dataset["pfts1d_topounit"][:], dtype=int),
                    "pft": np.asarray(dataset["pfts1d_itype_veg"][:], dtype=int),
                    "active": np.asarray(dataset["pfts1d_active"][:], dtype=int),
                    "weight": np.asarray(dataset["pfts1d_wtgcell"][:], dtype=float),
                }
    dates = np.asarray(dates, dtype=object)
    arrays = {name: np.concatenate(values, axis=0) for name, values in arrays.items()}
    growing = np.asarray([
        args.start_month <= date.month <= args.end_month for date in dates
    ])

    def weighted_series(variable: str, selected: np.ndarray) -> np.ndarray:
        area = metadata["weight"][selected].sum()
        return np.nansum(
            arrays[variable][:, selected] * metadata["weight"][selected], axis=1
        ) / area

    rows = []
    selections = {}
    for name, topounit in TOPOUNITS.items():
        active_topounit = (
            (metadata["active"] == 1)
            & (metadata["topounit"] == topounit)
            & (metadata["weight"] > 0.0)
        )
        selections[f"{name}_all_pfts"] = active_topounit
        moss = active_topounit & (metadata["pft"] == PFT_MOSS)
        if np.any(moss):
            selections[f"{name}_moss_patch"] = moss
    selections["bog_all_pfts"] = selections["hollow_all_pfts"] | selections["hummock_all_pfts"]

    for label, selected in selections.items():
        components = {
            name: weighted_series(name, selected) * SECONDS_PER_DAY
            for name in ("QVEGT", "QVEGE", "QSOIL")
        }
        total = sum(components.values())
        values = total[growing]
        indices = np.flatnonzero(growing)
        peak_global = indices[int(np.nanargmax(values))]
        candidate_years = sorted({date.year for date in dates})
        years = [
            year for year in candidate_years
            if np.count_nonzero([date.year == year for date in dates]) >= 360
        ]
        annual_total = [
            np.nansum(total[np.asarray([date.year == year for date in dates])])
            for year in years
        ]
        row = {
            "series": label,
            "growing_season": f"months {args.start_month}-{args.end_month}",
            "mean_annual_et_mm_year": float(np.nanmean(annual_total)),
            "min_annual_et_mm_year": float(np.nanmin(annual_total)),
            "max_annual_et_mm_year": float(np.nanmax(annual_total)),
            "peak_daily_et_mm_day": float(total[peak_global]),
            "peak_date": str(dates[peak_global]),
            "p99_daily_et_mm_day": float(np.nanpercentile(values, 99.0)),
            "mean_daily_et_mm_day": float(np.nanmean(values)),
            "peak_qvegt_mm_day": float(components["QVEGT"][peak_global]),
            "peak_qvege_mm_day": float(components["QVEGE"][peak_global]),
            "peak_qsoil_mm_day": float(components["QSOIL"][peak_global]),
            "zero_npp_days": "",
            "zero_npp_mean_et_mm_day": "",
            "zero_npp_peak_et_mm_day": "",
            "zero_gpp_days": "",
            "zero_gpp_mean_et_mm_day": "",
            "zero_gpp_peak_et_mm_day": "",
            "zero_gpp_peak_qvegt_mm_day": "",
            "zero_gpp_peak_qvege_mm_day": "",
            "zero_gpp_peak_qsoil_mm_day": "",
        }
        if label.endswith("moss_patch"):
            npp = weighted_series("NPP", selected) * SECONDS_PER_DAY
            gpp = weighted_series("GPP", selected) * SECONDS_PER_DAY
            zero_npp = growing & (npp <= 0.0)
            zero_gpp = growing & (gpp <= 1.0e-6)
            zero_gpp_peak = (
                np.flatnonzero(zero_gpp)[int(np.nanargmax(total[zero_gpp]))]
                if np.any(zero_gpp) else None
            )
            row.update({
                "zero_npp_days": int(np.count_nonzero(zero_npp)),
                "zero_npp_mean_et_mm_day": (
                    float(np.nanmean(total[zero_npp])) if np.any(zero_npp) else np.nan
                ),
                "zero_npp_peak_et_mm_day": (
                    float(np.nanmax(total[zero_npp])) if np.any(zero_npp) else np.nan
                ),
                "zero_gpp_days": int(np.count_nonzero(zero_gpp)),
                "zero_gpp_mean_et_mm_day": (
                    float(np.nanmean(total[zero_gpp])) if np.any(zero_gpp) else np.nan
                ),
                "zero_gpp_peak_et_mm_day": (
                    float(np.nanmax(total[zero_gpp])) if np.any(zero_gpp) else np.nan
                ),
                "zero_gpp_peak_qvegt_mm_day": (
                    float(components["QVEGT"][zero_gpp_peak])
                    if zero_gpp_peak is not None else np.nan
                ),
                "zero_gpp_peak_qvege_mm_day": (
                    float(components["QVEGE"][zero_gpp_peak])
                    if zero_gpp_peak is not None else np.nan
                ),
                "zero_gpp_peak_qsoil_mm_day": (
                    float(components["QSOIL"][zero_gpp_peak])
                    if zero_gpp_peak is not None else np.nan
                ),
            })
        rows.append(row)

    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    for row in rows:
        print(row)


if __name__ == "__main__":
    main()
