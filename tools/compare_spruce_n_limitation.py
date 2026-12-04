#!/usr/bin/env python3
"""Compare SPRUCE nutrient-limited and nutrient-unlimited spinup experiments."""

from __future__ import annotations

import argparse
import csv
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
from netCDF4 import Dataset, num2date
import numpy as np


SECONDS_PER_DAY = 86400.0
BOG_TOPOUNITS = (2, 3)
PFTS = {
    "Evergreen tree": 3,
    "Deciduous tree": 5,
    "Shrub": 14,
    "Sphagnum": 18,
}


def arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--limited-run", type=Path, required=True)
    parser.add_argument("--unlimited-run", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--start-year", type=int, default=12)
    parser.add_argument("--end-year", type=int, default=18)
    return parser.parse_args()


def history_files(run_dir: Path, start_year: int, end_year: int) -> list[Path]:
    paths = []
    for path in sorted(run_dir.glob("*.elm.h3.*.nc")):
        year = int(path.name.split(".h3.", 1)[1][:4])
        if start_year <= year <= end_year:
            paths.append(path)
    expected = end_year - start_year + 1
    if len(paths) != expected:
        raise RuntimeError(
            f"Expected {expected} h3 files for years {start_year}-{end_year} "
            f"in {run_dir}, found {len(paths)}"
        )
    return paths


def read_case(run_dir: Path, start_year: int, end_year: int) -> dict:
    chunks = {name: [] for name in (
        "dates", "zwt", "h2osfc", "acrotelm", "p90", "npp",
    )}
    metadata = None
    for path in history_files(run_dir, start_year, end_year):
        with Dataset(path) as dataset:
            time = dataset.variables["time"]
            chunks["dates"].extend(
                num2date(
                    time[:], time.units,
                    calendar=getattr(time, "calendar", "noleap"),
                    only_use_cftime_datetimes=True,
                )
            )
            for key, variable in (
                ("zwt", "ZWT"),
                ("h2osfc", "H2OSFC"),
                ("acrotelm", "PEAT_ACROTELM_DEPTH"),
                ("p90", "PEAT_ZWT_GS_P90"),
                ("npp", "NPP"),
            ):
                chunks[key].append(np.ma.filled(dataset[variable][:], np.nan))
            if metadata is None:
                metadata = {
                    "col_topounit": np.asarray(dataset["cols1d_topounit"][:], dtype=int),
                    "pft_topounit": np.asarray(dataset["pfts1d_topounit"][:], dtype=int),
                    "pft_type": np.asarray(dataset["pfts1d_itype_veg"][:], dtype=int),
                    "pft_active": np.asarray(dataset["pfts1d_active"][:], dtype=int),
                    "pft_weight": np.asarray(dataset["pfts1d_wtgcell"][:], dtype=float),
                }
    result = {"dates": np.asarray(chunks.pop("dates"), dtype=object)}
    result.update({key: np.concatenate(value, axis=0) for key, value in chunks.items()})
    result.update(metadata)
    return result


def summarize(label: str, data: dict) -> tuple[dict, dict[str, float]]:
    months = np.asarray([date.month for date in data["dates"]], dtype=int)
    thawed_season = (months >= 4) & (months <= 11)
    columns = {
        "Hollow": int(np.flatnonzero(data["col_topounit"] == 2)[0]),
        "Hummock": int(np.flatnonzero(data["col_topounit"] == 3)[0]),
    }
    wth = -data["zwt"] + data["h2osfc"] / 1000.0
    row = {"case": label}
    for name, column in columns.items():
        key = name.lower()
        values = wth[thawed_season, column]
        row[f"{key}_apr_nov_mean_wth_cm"] = 100.0 * np.nanmean(values)
        row[f"{key}_apr_nov_p10_wth_cm"] = 100.0 * np.nanpercentile(values, 10.0)
        row[f"{key}_apr_nov_p90_wth_cm"] = 100.0 * np.nanpercentile(values, 90.0)
        row[f"{key}_acrotelm_cm"] = 100.0 * np.nanmean(
            data["acrotelm"][thawed_season, column]
        )
        row[f"{key}_gs_p90_depth_cm"] = 100.0 * np.nanmean(
            data["p90"][thawed_season, column]
        )

    bog = (
        (data["pft_active"] == 1)
        & np.isin(data["pft_topounit"], BOG_TOPOUNITS)
        & (data["pft_weight"] > 0.0)
    )
    bog_area = data["pft_weight"][bog].sum()
    if bog_area <= 0.0:
        raise RuntimeError("No active hummock/hollow PFT area found")
    annual_npp = {}
    for name, pft in PFTS.items():
        selected = bog & (data["pft_type"] == pft)
        daily_flux = np.nansum(
            data["npp"][:, selected] * data["pft_weight"][selected], axis=1
        ) / bog_area
        annual_npp[name] = np.nanmean([
            np.nansum(daily_flux[
                np.asarray([date.year == year for date in data["dates"]])
            ]) * SECONDS_PER_DAY
            for year in sorted({date.year for date in data["dates"]})
        ])
        row[f"npp_{name.lower().replace(' ', '_')}_gC_m2_yr"] = annual_npp[name]
    annual_npp["Total"] = sum(annual_npp.values())
    row["npp_total_gC_m2_yr"] = annual_npp["Total"]
    for topounit_name, topounit_index in (("hollow", 2), ("hummock", 3)):
        selected = (
            (data["pft_active"] == 1)
            & (data["pft_topounit"] == topounit_index)
            & np.isin(data["pft_type"], tuple(PFTS.values()))
            & (data["pft_weight"] > 0.0)
        )
        area = data["pft_weight"][selected].sum()
        daily_flux = np.nansum(
            data["npp"][:, selected] * data["pft_weight"][selected], axis=1
        ) / area
        row[f"npp_{topounit_name}_gC_m2_yr"] = np.nanmean([
            np.nansum(daily_flux[
                np.asarray([date.year == year for date in data["dates"]])
            ]) * SECONDS_PER_DAY
            for year in sorted({date.year for date in data["dates"]})
        ])
    return row, {"wth": wth, "columns": columns, "npp": annual_npp}


def plot(rows: list[dict], details: list[dict], output: Path) -> None:
    colors = ("#2166ac", "#b2182b")
    linestyles = ("-", "-")
    fig, axes = plt.subplots(2, 2, figsize=(13.0, 8.2), constrained_layout=True)
    for row, detail, color, linestyle in zip(rows, details, colors, linestyles):
        years = len(detail["wth"]) / 365.0
        x = np.arange(len(detail["wth"])) / 365.0
        for axis, name in zip(axes[0], ("Hollow", "Hummock")):
            column = detail["columns"][name]
            axis.plot(
                x, 100.0 * detail["wth"][:, column], color=color,
                linestyle=linestyle, linewidth=0.75, label=row["case"],
            )
            axis.set_xlim(0.0, years)
    for axis, name in zip(axes[0], ("Hollow", "Hummock")):
        axis.axhline(0.0, color="0.35", linewidth=0.8)
        axis.set(
            title=f"{name} water-table height",
            xlabel="Final-spinup year",
            ylabel="Height relative to local surface (cm)",
        )
        axis.grid(alpha=0.2)
    axes[0, 0].legend(frameon=False)

    labels = [*PFTS, "Total"]
    x = np.arange(len(labels))
    width = 0.36
    for index, (row, detail, color) in enumerate(zip(rows, details, colors)):
        axes[1, 0].bar(
            x + (index - 0.5) * width,
            [detail["npp"][name] for name in labels],
            width, color=color, alpha=0.85, label=row["case"],
        )
    axes[1, 0].set(
        title="Hummock+hollow NPP",
        ylabel=r"g C m$^{-2}$ yr$^{-1}$",
        xticks=x,
        xticklabels=labels,
    )
    axes[1, 0].tick_params(axis="x", rotation=22)
    axes[1, 0].grid(axis="y", alpha=0.2)
    axes[1, 0].legend(frameon=False)

    metric_labels = ("Hollow mean", "Hummock mean", "Hollow P10", "Hummock P10")
    metric_keys = (
        "hollow_apr_nov_mean_wth_cm", "hummock_apr_nov_mean_wth_cm",
        "hollow_apr_nov_p10_wth_cm", "hummock_apr_nov_p10_wth_cm",
    )
    x = np.arange(len(metric_labels))
    for index, (row, color) in enumerate(zip(rows, colors)):
        axes[1, 1].bar(
            x + (index - 0.5) * width,
            [row[key] for key in metric_keys],
            width, color=color, alpha=0.85, label=row["case"],
        )
    axes[1, 1].axhline(0.0, color="0.35", linewidth=0.8)
    axes[1, 1].set(
        title="April–November water-table summary",
        ylabel="Height relative to local surface (cm)",
        xticks=x,
        xticklabels=metric_labels,
    )
    axes[1, 1].tick_params(axis="x", rotation=22)
    axes[1, 1].grid(axis="y", alpha=0.2)
    fig.suptitle("SPRUCE nitrogen-limitation upper-bound experiment")
    fig.savefig(output, dpi=210)
    plt.close(fig)


def main() -> None:
    args = arguments()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    cases = (
        ("N limited", args.limited_run),
        ("N unlimited", args.unlimited_run),
    )
    summarized = [
        summarize(label, read_case(path, args.start_year, args.end_year))
        for label, path in cases
    ]
    rows = [item[0] for item in summarized]
    details = [item[1] for item in summarized]
    with (args.output_dir / "n_limitation_comparison.csv").open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    plot(rows, details, args.output_dir / "n_limitation_comparison.png")
    for row in rows:
        print(row)


if __name__ == "__main__":
    main()
