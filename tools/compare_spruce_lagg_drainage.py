#!/usr/bin/env python3
"""Compare the legacy SPRUCE drainage offset with the shared lagg outlet."""

from __future__ import annotations

import argparse
import csv
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from netCDF4 import Dataset, num2date
import numpy as np


SECONDS_PER_YEAR = 365.0 * 86400.0
TOPOUNITS = ("Nominal fen", "Hollow", "Hummock")
OUTLET_HEIGHT_CM = (-35.0, -40.0, -55.0)


def arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline-run", type=Path, required=True)
    parser.add_argument("--lagg-run", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--start-year", type=int, default=49)
    parser.add_argument("--end-year", type=int, default=55)
    return parser.parse_args()


def history_files(run_dir: Path, start_year: int, end_year: int) -> list[Path]:
    paths = []
    for year in range(start_year, end_year + 1):
        matches = sorted(run_dir.glob(f"*.elm.h3.{year:04d}-*.nc"))
        if len(matches) != 1:
            raise RuntimeError(f"Expected one h3 file for year {year} in {run_dir}, found {len(matches)}")
        paths.append(matches[0])
    return paths


def read_case(run_dir: Path, start_year: int, end_year: int) -> dict:
    variables = ("ZWT", "H2OSFC", "SOILICE", "QDRAI", "QOVER", "QH2OSFC", "QFLX_LAT_AQU")
    chunks = {name: [] for name in variables}
    dates = []
    for path in history_files(run_dir, start_year, end_year):
        with Dataset(path) as dataset:
            time = dataset["time"]
            dates.extend(num2date(
                time[:], time.units,
                calendar=getattr(time, "calendar", "noleap"),
                only_use_cftime_datetimes=True,
            ))
            for name in variables:
                chunks[name].append(np.ma.filled(dataset[name][:], np.nan))
    result = {name: np.concatenate(parts, axis=0) for name, parts in chunks.items()}
    result["dates"] = np.asarray(dates, dtype=object)
    return result


def summarize(label: str, data: dict) -> tuple[list[dict], dict]:
    months = np.asarray([date.month for date in data["dates"]], dtype=int)
    growing = (months >= 4) & (months <= 11)
    wth = -data["ZWT"][:, :3] + data["H2OSFC"][:, :3] / 1000.0
    rows = []
    for column, name in enumerate(TOPOUNITS):
        values = wth[growing, column]
        rows.append({
            "case": label,
            "topounit": name,
            "apr_nov_mean_wth_cm": 100.0 * np.nanmean(values),
            "apr_nov_p10_wth_cm": 100.0 * np.nanpercentile(values, 10.0),
            "apr_nov_min_wth_cm": 100.0 * np.nanmin(values),
            "apr_nov_max_wth_cm": 100.0 * np.nanmax(values),
            "maximum_ponding_mm": np.nanmax(data["H2OSFC"][:, column]),
            "qdrai_mm_yr": np.nanmean(data["QDRAI"][:, column]) * SECONDS_PER_YEAR,
            "qh2osfc_mm_yr": np.nanmean(data["QH2OSFC"][:, column]) * SECONDS_PER_YEAR,
            "qover_mm_yr": np.nanmean(data["QOVER"][:, column]) * SECONDS_PER_YEAR,
        })
    return rows, {"growing": growing, "wth": wth}


def shade_boolean(axis, x: np.ndarray, flag: np.ndarray) -> None:
    padded = np.r_[False, flag, False]
    transitions = np.flatnonzero(padded[1:] != padded[:-1])
    for start, stop in transitions.reshape(-1, 2):
        axis.axvspan(x[start], x[stop - 1] + 1.0 / 365.0, color="0.88", linewidth=0, zorder=0)


def make_plot(baseline: dict, lagg: dict, baseline_rows: list[dict], lagg_rows: list[dict], output: Path) -> None:
    dates = lagg["dates"]
    x = np.asarray([date.year + (date.dayofyr - 1) / 365.0 for date in dates])
    months = np.asarray([date.month for date in dates])
    growing = (months >= 4) & (months <= 11)

    fig, axes = plt.subplots(3, 1, figsize=(13.2, 9.0), sharex=True, constrained_layout=True)
    for column, (axis, name, outlet) in enumerate(zip(axes, TOPOUNITS, OUTLET_HEIGHT_CM)):
        ice = np.any(lagg["SOILICE"][:, :, column] > 0.01, axis=1) & growing
        shade_boolean(axis, x, ice)
        for data, label, color, style in (
            (baseline, "Previous +3 m offset", "#7f7f7f", "--"),
            (lagg, "Shared 0.4 m lagg outlet", "#2166ac", "-"),
        ):
            y = 100.0 * (-data["ZWT"][:, column] + data["H2OSFC"][:, column] / 1000.0)
            axis.plot(x, np.where(growing, y, np.nan), color=color, linestyle=style,
                      linewidth=0.8, label=label)
        axis.axhline(0.0, color="0.25", linewidth=0.7)
        axis.axhline(outlet, color="#b2182b", linewidth=1.0, linestyle=":", label="Lagg outlet")
        old = baseline_rows[column]
        new = lagg_rows[column]
        text = (
            f"Previous: mean {old['apr_nov_mean_wth_cm']:.1f} cm; "
            f"QDRAI {old['qdrai_mm_yr']:.2f} mm yr$^{{-1}}$\n"
            f"Lagg: mean {new['apr_nov_mean_wth_cm']:.1f} cm; "
            f"QDRAI {new['qdrai_mm_yr']:.1f} mm yr$^{{-1}}$"
        )
        axis.text(0.01, 0.04, text, transform=axis.transAxes, fontsize=8.5,
                  va="bottom", ha="left", bbox={"facecolor": "white", "alpha": 0.82, "edgecolor": "0.75"})
        axis.set(title=name, ylabel="Water-table height\nrelative to surface (cm)")
        axis.grid(alpha=0.18)
    axes[0].legend(loc="upper right", ncol=3, frameon=False)
    axes[-1].set_xlabel("Model year (April–November shown; gray indicates soil ice)")
    fig.suptitle("SPRUCE accelerated spinup: effect of shared lagg drainage, final seven years")
    fig.savefig(output, dpi=210)
    plt.close(fig)


def main() -> None:
    args = arguments()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    baseline = read_case(args.baseline_run, args.start_year, args.end_year)
    lagg = read_case(args.lagg_run, args.start_year, args.end_year)
    baseline_rows, _ = summarize("Previous +3 m offset", baseline)
    lagg_rows, _ = summarize("Shared 0.4 m lagg outlet", lagg)
    rows = baseline_rows + lagg_rows
    with (args.output_dir / "lagg_drainage_summary.csv").open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    make_plot(baseline, lagg, baseline_rows, lagg_rows, args.output_dir / "lagg_drainage_wt_last7.png")
    for row in rows:
        print(row)


if __name__ == "__main__":
    main()
