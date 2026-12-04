#!/usr/bin/env python3
"""Summarize the mature-restart SPRUCE moss extkn sensitivity sweep."""

from __future__ import annotations

import argparse
import csv
import re
from pathlib import Path

import matplotlib.pyplot as plt
import netCDF4
import numpy as np


MOSS_PFT = 18
BOG_TOPOUNITS = (2, 3)  # one-based history indices: hollow, hummock
EXTKN_BY_MEMBER = {1: 0.30, 2: 0.15, 3: 0.10}


def read_member(member_dir: Path):
    files = sorted(member_dir.glob("*.elm.h0.*.nc"))
    if not files:
        raise FileNotFoundError(f"No monthly h0 files in {member_dir}")

    records = {}
    moss_cover = None
    bog_weights = None
    moss_indices = None

    for path in files:
        match = re.search(r"\.h0\.(\d{4})-(\d{2})\.nc$", path.name)
        if match is None:
            continue
        year = int(match.group(1))
        with netCDF4.Dataset(path) as dataset:
            if moss_indices is None:
                active = np.asarray(dataset.variables["pfts1d_active"][:]) > 0
                pft_type = np.asarray(dataset.variables["pfts1d_itype_veg"][:])
                topounit = np.asarray(dataset.variables["pfts1d_topounit"][:])
                moss_indices = np.where(
                    active
                    & (pft_type == MOSS_PFT)
                    & np.isin(topounit, BOG_TOPOUNITS)
                )[0]
                if moss_indices.size != 2:
                    raise RuntimeError(
                        f"Expected hollow and hummock moss patches; found {moss_indices}"
                    )
                weight_grid = np.asarray(dataset.variables["pfts1d_wtgcell"][:])
                weight_topounit = np.asarray(
                    dataset.variables["pfts1d_wttopounit"][:]
                )
                moss_cover_values = weight_topounit[moss_indices]
                if not np.allclose(moss_cover_values, moss_cover_values[0]):
                    raise RuntimeError("Moss cover differs between hollow and hummock")
                moss_cover = float(moss_cover_values[0])
                topounit_area = (
                    weight_grid[moss_indices] / weight_topounit[moss_indices]
                )
                bog_weights = topounit_area / topounit_area.sum()

            seconds = float(np.diff(dataset.variables["time_bounds"][:])[0]) * 86400.0
            record = records.setdefault(
                year,
                {
                    "seconds": 0.0,
                    "gpp_patch": 0.0,
                    "npp_patch": 0.0,
                    "tlai": 0.0,
                    "psnsun": 0.0,
                    "psnsha": 0.0,
                    "laisun": 0.0,
                    "laisha": 0.0,
                    "vcmax25top": 0.0,
                },
            )
            record["seconds"] += seconds
            for variable, key in (("GPP", "gpp_patch"), ("NPP", "npp_patch")):
                values = np.ma.filled(
                    dataset.variables[variable][0, moss_indices], np.nan
                )
                record[key] += float(np.sum(values * bog_weights)) * seconds
            for variable, key in (
                ("TLAI", "tlai"),
                ("PSNSUN", "psnsun"),
                ("PSNSHA", "psnsha"),
                ("LAISUN", "laisun"),
                ("LAISHA", "laisha"),
                ("VCMAX25TOP", "vcmax25top"),
            ):
                values = np.ma.filled(
                    dataset.variables[variable][0, moss_indices], np.nan
                )
                record[key] += float(np.sum(values * bog_weights)) * seconds

    rows = []
    for year, record in sorted(records.items()):
        row = {"year": year, **record}
        row["gpp_plot"] = record["gpp_patch"] * moss_cover
        row["npp_plot"] = record["npp_patch"] * moss_cover
        for key in (
            "tlai",
            "psnsun",
            "psnsha",
            "laisun",
            "laisha",
            "vcmax25top",
        ):
            row[key] = record[key] / record["seconds"]
        rows.append(row)
    return rows, moss_cover, bog_weights


def summarize(rows, years):
    selected = [row for row in rows if row["year"] in years]
    return {
        key: float(np.mean([row[key] for row in selected]))
        for key in (
            "gpp_patch",
            "npp_patch",
            "gpp_plot",
            "npp_plot",
            "tlai",
            "psnsun",
            "psnsha",
            "laisun",
            "laisha",
            "vcmax25top",
        )
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("base", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    arguments = parser.parse_args()
    arguments.output.mkdir(parents=True, exist_ok=True)

    results = {}
    for member, extkn in EXTKN_BY_MEMBER.items():
        rows, moss_cover, bog_weights = read_member(
            arguments.base / f"g{member:05d}"
        )
        results[extkn] = rows

    annual_path = arguments.output / "moss_extkn_annual.csv"
    fields = [
        "extkn",
        "year",
        "gpp_patch",
        "npp_patch",
        "gpp_plot",
        "npp_plot",
        "tlai",
        "psnsun",
        "psnsha",
        "laisun",
        "laisha",
        "vcmax25top",
    ]
    with annual_path.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        for extkn, rows in results.items():
            for row in rows:
                writer.writerow({key: extkn if key == "extkn" else row[key] for key in fields})

    summary_rows = []
    for extkn, rows in results.items():
        years = [row["year"] for row in rows]
        for period, selected_years in (
            ("year1", years[:1]),
            ("all9", years),
            ("last3", years[-3:]),
        ):
            summary_rows.append(
                {"extkn": extkn, "period": period, **summarize(rows, selected_years)}
            )
    summary_path = arguments.output / "moss_extkn_summary.csv"
    with summary_path.open("w", newline="") as stream:
        writer = csv.DictWriter(
            stream,
            fieldnames=[
                "extkn",
                "period",
                "gpp_patch",
                "npp_patch",
                "gpp_plot",
                "npp_plot",
                "tlai",
                "psnsun",
                "psnsha",
                "laisun",
                "laisha",
                "vcmax25top",
            ],
        )
        writer.writeheader()
        writer.writerows(summary_rows)

    colors = {0.30: "#555555", 0.15: "#2b8cbe", 0.10: "#006d2c"}
    figure, axes = plt.subplots(2, 2, figsize=(11, 7.5), sharex=True)
    panels = (
        ("gpp_plot", "Moss GPP contribution\n(g C m$^{-2}$ bog yr$^{-1}$)"),
        ("npp_plot", "Moss NPP contribution\n(g C m$^{-2}$ bog yr$^{-1}$)"),
        ("tlai", "Moss-patch LAI"),
        ("psnsha", "Shaded-leaf photosynthesis\n($\\mu$mol CO$_2$ m$^{-2}$ leaf s$^{-1}$)"),
    )
    for axis, (key, label) in zip(axes.flat, panels):
        for extkn, rows in results.items():
            axis.plot(
                [row["year"] for row in rows],
                [row[key] for row in rows],
                marker="o",
                linewidth=1.7,
                color=colors[extkn],
                label=f"extkn = {extkn:g}",
            )
        axis.set_ylabel(label)
        axis.grid(alpha=0.25)
    axes[0, 1].axhline(120.0, color="#b2182b", linestyle="--", linewidth=1.2)
    axes[1, 0].set_xlabel("Model year")
    axes[1, 1].set_xlabel("Model year")
    handles, labels = axes[0, 0].get_legend_handles_labels()
    figure.legend(
        handles,
        labels,
        loc="upper center",
        bbox_to_anchor=(0.5, 0.965),
        ncol=3,
        frameon=False,
    )
    figure.suptitle(
        "SPRUCE mature-restart moss photosynthetic-capacity extinction sweep",
        y=0.995,
    )
    figure.tight_layout(rect=(0, 0, 1, 0.90))
    plot_path = arguments.output / "moss_extkn_sweep.png"
    figure.savefig(plot_path, dpi=180)
    plt.close(figure)

    print(f"moss_cover={moss_cover:.6f}")
    print(f"bog_weights={bog_weights.tolist()}")
    for row in summary_rows:
        if row["period"] in ("year1", "last3"):
            print(
                f"extkn={row['extkn']:.2f} {row['period']} "
                f"GPP={row['gpp_plot']:.2f} NPP={row['npp_plot']:.2f} "
                f"LAI={row['tlai']:.2f} PSNSHA={row['psnsha']:.3f}"
            )
    print(annual_path)
    print(summary_path)
    print(plot_path)


if __name__ == "__main__":
    main()
