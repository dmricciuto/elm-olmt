#!/usr/bin/env python3
"""Compare the long SPRUCE moss-extinction-coefficient experiment."""

from __future__ import annotations

import argparse
import csv
import re
from pathlib import Path

import matplotlib.pyplot as plt
import netCDF4
import numpy as np


MOSS_PFT = 18
SHRUB_PFT = 14
BOG_TOPOUNITS = (2, 3)
MEMBERS = {1: (0.30, "reference"), 2: (0.15, "moss extkn = 0.15")}


def weighted_patch_indices(dataset, pft_type):
    active = np.asarray(dataset["pfts1d_active"][:]) > 0
    pft = np.asarray(dataset["pfts1d_itype_veg"][:])
    topounit = np.asarray(dataset["pfts1d_topounit"][:])
    indices = np.where(active & (pft == pft_type) & np.isin(topounit, BOG_TOPOUNITS))[0]
    topounit_area = (
        np.asarray(dataset["pfts1d_wtgcell"][:])[indices]
        / np.asarray(dataset["pfts1d_wttopounit"][:])[indices]
    )
    weights = topounit_area / topounit_area.sum()
    cover = float(np.asarray(dataset["pfts1d_wttopounit"][:])[indices][0])
    return indices, weights, cover


def read_member(paths):
    rows = []
    for stage, base in paths:
        for path in sorted(base.glob("*.elm.h1.*.nc")):
            match = re.search(r"\.h1\.(\d{4})-", path.name)
            if match is None:
                continue
            with netCDF4.Dataset(path) as dataset:
                seconds = float(np.diff(dataset["time_bounds"][:])[0]) * 86400.0
                if seconds < 0.5 * 365.0 * 86400.0:
                    continue
                years = seconds / (365.0 * 86400.0)
                moss, weights, moss_cover = weighted_patch_indices(dataset, MOSS_PFT)
                shrub, shrub_weights, _ = weighted_patch_indices(dataset, SHRUB_PFT)

                def moss_mean(name):
                    return float(np.sum(np.asarray(dataset[name][0, moss]) * weights))

                stage_offset = 100 if stage == "final" else 0
                row = {
                    "stage": stage,
                    "year_end": stage_offset + int(match.group(1)) - 1,
                    "year_mid": stage_offset + int(match.group(1)) - 1 - 0.5 * years,
                    "interval_years": years,
                    "gpp": moss_mean("GPP") * seconds / years * moss_cover,
                    "npp": moss_mean("NPP") * seconds / years * moss_cover,
                    "ar": moss_mean("AR") * seconds / years * moss_cover,
                    "lai": moss_mean("TLAI"),
                    "leafc": moss_mean("LEAFC"),
                    "frootc": moss_mean("FROOTC"),
                    "totvegc": moss_mean("TOTVEGC"),
                    "btran": moss_mean("BTRAN"),
                    "shrub_lai": float(
                        np.sum(np.asarray(dataset["TLAI"][0, shrub]) * shrub_weights)
                    ),
                }
                rows.append(row)
    return sorted(rows, key=lambda row: row["year_mid"])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--ad-base", type=Path, required=True)
    parser.add_argument("--final-base", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)

    results = {}
    for member, (extkn, label) in MEMBERS.items():
        paths = [
            ("AD", args.ad_base / f"g{member:05d}"),
            ("final", args.final_base / f"g{member:05d}"),
        ]
        results[member] = read_member(paths)

    fields = ["member", "extkn", "label", "stage", "year_end", "year_mid",
              "interval_years", "gpp", "npp", "ar", "lai", "leafc", "frootc",
              "totvegc", "btran", "shrub_lai"]
    with (args.output / "moss_extkn_long.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        for member, rows in results.items():
            extkn, label = MEMBERS[member]
            for row in rows:
                writer.writerow({"member": member, "extkn": extkn, "label": label, **row})

    colors = {1: "#555555", 2: "#0072B2"}
    figure, axes = plt.subplots(2, 2, figsize=(10.5, 7.2), sharex=True)
    panels = [
        ("gpp", "Moss GPP contribution\n(g C m$^{-2}$ bog yr$^{-1}$)"),
        ("npp", "Moss NPP contribution\n(g C m$^{-2}$ bog yr$^{-1}$)"),
        ("lai", "Moss-patch LAI"),
        ("shrub_lai", "Shrub-patch LAI"),
    ]
    for axis, (key, ylabel) in zip(axes.flat, panels):
        for member, rows in results.items():
            _, label = MEMBERS[member]
            axis.plot([row["year_mid"] for row in rows], [row[key] for row in rows],
                      marker="o", color=colors[member], label=label)
        axis.axvline(25, color="#999999", linestyle="--", linewidth=1,
                     label="N limitation enabled" if key == "gpp" else None)
        axis.axvline(100, color="#999999", linestyle=":", linewidth=1)
        axis.set_ylabel(ylabel)
        axis.grid(alpha=0.25)
    axes[1, 0].set_xlabel("Model year")
    axes[1, 1].set_xlabel("Model year")
    handles, labels = axes[0, 0].get_legend_handles_labels()
    figure.legend(handles, labels, loc="upper center", bbox_to_anchor=(0.5, 0.925),
                  ncol=3, frameon=False)
    figure.suptitle("SPRUCE 100-year AD + 10-year final moss extkn experiment", y=0.985)
    figure.subplots_adjust(left=0.09, right=0.98, bottom=0.09, top=0.82,
                           hspace=0.20, wspace=0.20)
    figure.savefig(args.output / "moss_extkn_long.png", dpi=180)
    plt.close(figure)

    for member, rows in results.items():
        extkn, label = MEMBERS[member]
        last = rows[-1]
        print(f"{label}: extkn={extkn:.2f}, final interval "
              f"GPP={last['gpp']:.2f}, NPP={last['npp']:.2f}, LAI={last['lai']:.3f}")


if __name__ == "__main__":
    main()
