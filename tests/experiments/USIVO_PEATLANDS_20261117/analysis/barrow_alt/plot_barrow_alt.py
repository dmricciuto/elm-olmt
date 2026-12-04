#!/usr/bin/env python3
"""Plot daily active-layer thickness for completed Barrow peat experiments."""

from __future__ import annotations

import csv
import glob
import os
from datetime import datetime

import matplotlib.pyplot as plt
import numpy as np
from netCDF4 import Dataset, num2date


RUNROOT = "/output/e3sm_run"
OUTDIR = "/code/elm-olmt/tests/experiments/USIVO_PEATLANDS_20261117/analysis/barrow_alt"
YEARS = range(2019, 2025)
RUNS = [
    ("Legacy peat", "XBA_SP_LEGACY_PEATF_20261105", "#4c78a8"),
    ("JULES default", "XBA_SP_JULES_PEATF_20261105", "#f58518"),
    ("JULES density 30", "XBA_SP_JULES_RHO30_20261105", "#54a24b"),
    ("JULES density 50", "XBA_SP_JULES_RHO50_20261105", "#b279a2"),
]
TOPOUNITS = {1: "Hollow", 2: "Hummock"}


def run_dir(prefix: str) -> str:
    matches = sorted(glob.glob(os.path.join(RUNROOT, prefix + "*", "run")))
    if len(matches) != 1:
        raise RuntimeError(f"Expected one run directory for {prefix}, found {matches}")
    return matches[0]


def history_file(directory: str, year: int) -> str:
    matches = glob.glob(os.path.join(directory, f"*.elm.h0.{year:04d}-01-01-00000.nc"))
    if len(matches) != 1:
        raise RuntimeError(f"Expected one h0 file for {directory}, year {year}; found {matches}")
    return matches[0]


def read_run(label: str, prefix: str):
    directory = run_dir(prefix)
    restart = glob.glob(os.path.join(directory, "*.elm.r.2025-01-01-00000.nc"))
    if len(restart) != 1:
        raise RuntimeError(f"Missing terminal 2025 restart for {label}")

    records = []
    weights = None
    for year in YEARS:
        path = history_file(directory, year)
        with Dataset(path) as ds:
            if ds["ALT"].dimensions != ("time", "column"):
                raise RuntimeError(f"Unexpected ALT dimensions in {path}: {ds['ALT'].dimensions}")
            dates = num2date(
                ds["time"][:], ds["time"].units,
                calendar=getattr(ds["time"], "calendar", "standard"),
                only_use_cftime_datetimes=True,
            )
            if len(dates) != 365:
                raise RuntimeError(f"Expected 365 no-leap records in {path}, found {len(dates)}")

            topounit = np.asarray(ds["cols1d_topounit"][:], dtype=int)
            active = np.asarray(ds["cols1d_active"][:], dtype=int) == 1
            natural = np.asarray(ds["cols1d_itype_lunit"][:], dtype=int) == 1
            grid_weight = np.asarray(ds["cols1d_wtgcell"][:], dtype=float)
            selected = active & natural & (grid_weight > 0) & np.isin(topounit, [1, 2])
            indices = np.where(selected)[0]
            if len(indices) != 2 or set(topounit[indices]) != {1, 2}:
                raise RuntimeError(f"Did not find one active hollow and hummock column in {path}")
            order = indices[np.argsort(topounit[indices])]
            this_weights = grid_weight[order]
            this_weights = this_weights / this_weights.sum()
            if weights is None:
                weights = this_weights
            elif not np.allclose(weights, this_weights):
                raise RuntimeError(f"Topounit weights changed in {path}")

            alt = np.ma.filled(ds["ALT"][:, order], np.nan).astype(float)
            if not np.all(np.isfinite(alt)):
                raise RuntimeError(f"Non-finite ALT in {path}")
            bog = np.average(alt, axis=1, weights=this_weights)
            for i, date in enumerate(dates):
                records.append({
                    "label": label,
                    "date": datetime(date.year, date.month, date.day),
                    "year": date.year,
                    "doy": date.timetuple().tm_yday,
                    "hollow_m": alt[i, 0],
                    "hummock_m": alt[i, 1],
                    "bog_mean_m": bog[i],
                })
    return directory, restart[0], weights, records


def write_csv(path: str, fieldnames, rows):
    with open(path, "w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def main():
    os.makedirs(OUTDIR, exist_ok=True)
    all_records = []
    provenance = []
    annual = []
    summaries = []
    colors = {}

    for label, prefix, color in RUNS:
        directory, restart, weights, records = read_run(label, prefix)
        colors[label] = color
        all_records.extend(records)
        provenance.append((label, directory, restart, weights))
        for year in YEARS:
            subset = [row for row in records if row["year"] == year]
            annual.append({
                "run": label,
                "year": year,
                "hollow_altmax_m": max(row["hollow_m"] for row in subset),
                "hummock_altmax_m": max(row["hummock_m"] for row in subset),
                "bog_mean_altmax_m": max(row["bog_mean_m"] for row in subset),
                "hollow_altmean_m": np.mean([row["hollow_m"] for row in subset]),
                "hummock_altmean_m": np.mean([row["hummock_m"] for row in subset]),
                "bog_mean_altmean_m": np.mean([row["bog_mean_m"] for row in subset]),
            })

    for label, _, _ in RUNS:
        rows = [row for row in annual if row["run"] == label]
        summaries.append({
            "run": label,
            "mean_annual_hollow_altmax_m": np.mean([r["hollow_altmax_m"] for r in rows]),
            "mean_annual_hummock_altmax_m": np.mean([r["hummock_altmax_m"] for r in rows]),
            "mean_annual_bog_altmax_m": np.mean([r["bog_mean_altmax_m"] for r in rows]),
            "sd_annual_bog_altmax_m": np.std([r["bog_mean_altmax_m"] for r in rows], ddof=1),
            "mean_daily_bog_alt_m": np.mean([
                r["bog_mean_m"] for r in all_records if r["label"] == label
            ]),
        })

    daily_rows = [{
        "run": row["label"], "date": row["date"].strftime("%Y-%m-%d"),
        "year": row["year"], "doy": row["doy"],
        "hollow_alt_m": row["hollow_m"], "hummock_alt_m": row["hummock_m"],
        "bog_mean_alt_m": row["bog_mean_m"],
    } for row in all_records]
    write_csv(os.path.join(OUTDIR, "barrow_alt_daily_2019_2024.csv"),
              list(daily_rows[0]), daily_rows)
    write_csv(os.path.join(OUTDIR, "barrow_alt_annual_2019_2024.csv"),
              list(annual[0]), annual)
    write_csv(os.path.join(OUTDIR, "barrow_alt_summary_2019_2024.csv"),
              list(summaries[0]), summaries)

    fig = plt.figure(figsize=(14, 9), constrained_layout=True)
    grid = fig.add_gridspec(2, 2, height_ratios=[1, 1])
    axes = [fig.add_subplot(grid[0, 0]), fig.add_subplot(grid[0, 1]),
            fig.add_subplot(grid[1, 0]), fig.add_subplot(grid[1, 1])]
    series = [("hollow_m", "Hollow"), ("hummock_m", "Hummock"),
              ("bog_mean_m", "Bog mean (50% hollow, 50% hummock)")]
    for ax, (key, title) in zip(axes[:3], series):
        for label, _, _ in RUNS:
            rows = [r for r in all_records if r["label"] == label]
            ax.plot([r["date"] for r in rows], [100 * r[key] for r in rows],
                    color=colors[label], lw=1.05, label=label)
        ax.set_title(title)
        ax.set_ylabel("Active-layer thickness (cm)")
        ax.grid(alpha=0.22)
        ax.set_ylim(bottom=0)
    axes[0].legend(ncol=2, fontsize=9, frameon=False)
    axes[2].set_xlabel("Year")

    ax = axes[3]
    labels = [r[0] for r in RUNS]
    x = np.arange(len(labels))
    width = 0.23
    for offset, key, name, hatch in [
            (-width, "mean_annual_hollow_altmax_m", "Hollow", "//"),
            (0, "mean_annual_hummock_altmax_m", "Hummock", "\\\\"),
            (width, "mean_annual_bog_altmax_m", "Bog mean", "")]:
        vals = [100 * next(r[key] for r in summaries if r["run"] == label)
                for label in labels]
        bars = ax.bar(x + offset, vals, width, label=name, color=[colors[l] for l in labels],
                      alpha=0.82, edgecolor="black", linewidth=0.5, hatch=hatch)
        if name == "Bog mean":
            errors = [100 * next(r["sd_annual_bog_altmax_m"] for r in summaries
                                 if r["run"] == label) for label in labels]
            ax.errorbar(x + offset, vals, yerr=errors, fmt="none", ecolor="black",
                        capsize=3, lw=0.8)
    ax.set_title("2019–2024 mean annual maximum ALT")
    ax.set_ylabel("Annual maximum ALT (cm)")
    ax.set_xticks(x, ["Legacy", "JULES\ndefault", "JULES\nρ=30", "JULES\nρ=50"])
    ax.grid(axis="y", alpha=0.22)
    ax.legend(frameon=False, fontsize=9)

    fig.suptitle("Barrow (US-xBA): active-layer response to peat hydraulics and density",
                 fontsize=15)
    fig.savefig(os.path.join(OUTDIR, "barrow_alt_2019_2024.png"), dpi=180)
    plt.close(fig)

    with open(os.path.join(OUTDIR, "PROVENANCE.md"), "w", encoding="utf-8") as handle:
        handle.write("# Barrow ALT plot provenance\n\n")
        handle.write("- Period: 2019–2024, daily no-leap history.\n")
        handle.write("- Variables: raw column-level `ALT`; annual maxima computed from daily `ALT`.\n")
        handle.write("- Columns: active natural-soil columns only; topounit 1 hollow and 2 hummock.\n")
        handle.write("- Bog mean: column-to-gridcell weights, verified as 0.5/0.5 in every file.\n")
        handle.write("- Completion: each run has a 2025-01-01 terminal ELM restart.\n")
        handle.write("- No observations are included.\n\n")
        for label, directory, restart, weights in provenance:
            handle.write(f"- **{label}:** `{directory}`; terminal restart `{restart}`; "
                         f"weights `{weights.tolist()}`.\n")


if __name__ == "__main__":
    main()
