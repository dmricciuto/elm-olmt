#!/usr/bin/env python3
"""Analyze the five selected 50-year paired-bog multicanopy AD members."""

from __future__ import annotations

import argparse
import csv
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import netCDF4
import numpy as np


SOURCE_IDS = {1: 140, 2: 306, 3: 387, 4: 438, 5: 494}
TOPOUNITS = {1: "Fen", 2: "Hollow", 3: "Hummock"}
PFTS = {3: "Evergreen tree", 5: "Deciduous tree", 14: "Shrub", 18: "Moss"}
COLORS = {
    1: "#1b9e77",
    2: "#d95f02",
    3: "#7570b3",
    4: "#e7298a",
    5: "#66a61e",
}
SECONDS_PER_DAY = 86400.0


def values(variable) -> np.ndarray:
    return np.ma.filled(np.ma.asarray(variable[:], dtype=float), np.nan)


def read_member(member: int, path: Path) -> list[dict]:
    rows = []
    with netCDF4.Dataset(path) as dataset:
        pft_type = np.asarray(dataset["pfts1d_itype_veg"][:], dtype=int)
        topounit = np.asarray(dataset["pfts1d_topounit"][:], dtype=int)
        bgc_active = np.asarray(dataset["pfts1d_bgc_active"][:], dtype=int) > 0
        bgc_weight = values(dataset["pfts1d_bgc_wtcol"])
        npp = values(dataset["NPP"])
        lai = values(dataset["TLAI"])
        bounds = values(dataset["time_bounds"])
        starts = netCDF4.num2date(
            bounds[:, 0],
            dataset["time"].units,
            calendar=getattr(dataset["time"], "calendar", "noleap"),
        )
        for time_index, start in enumerate(starts):
            days = float(bounds[time_index, 1] - bounds[time_index, 0])
            if days < 300.0:
                continue
            for top, top_name in TOPOUNITS.items():
                for pft, pft_name in PFTS.items():
                    selected = np.flatnonzero(
                        bgc_active
                        & (bgc_weight > 0.0)
                        & (topounit == top)
                        & (pft_type == pft)
                    )
                    if not selected.size:
                        continue
                    if selected.size != 1:
                        raise ValueError(
                            f"g{member:05d} topounit {top} PFT {pft}: "
                            f"expected one slot, got {selected.tolist()}"
                        )
                    slot = int(selected[0])
                    rows.append(
                        {
                            "member": member,
                            "source_member": SOURCE_IDS[member],
                            "year": int(start.year),
                            "topounit": top,
                            "topounit_name": top_name,
                            "pft": pft,
                            "pft_name": pft_name,
                            "tlai": float(lai[time_index, slot]),
                            "npp_gC_m2_yr": float(npp[time_index, slot] * days * SECONDS_PER_DAY),
                        }
                    )
    return rows


def write_csv(path: Path, rows: list[dict]) -> None:
    with path.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def summarize(rows: list[dict]) -> list[dict]:
    summary = []
    for member in SOURCE_IDS:
        for top, top_name in TOPOUNITS.items():
            for pft, pft_name in PFTS.items():
                group = sorted(
                    [
                        row
                        for row in rows
                        if row["member"] == member
                        and row["topounit"] == top
                        and row["pft"] == pft
                    ],
                    key=lambda row: row["year"],
                )
                if not group:
                    continue
                final_cycle = group[-9:]
                summary.append(
                    {
                        "member": member,
                        "source_member": SOURCE_IDS[member],
                        "topounit": top_name,
                        "pft": pft_name,
                        "year50_tlai": group[-1]["tlai"],
                        "year50_npp_gC_m2_yr": group[-1]["npp_gC_m2_yr"],
                        "final9_mean_tlai": float(np.mean([row["tlai"] for row in final_cycle])),
                        "final9_mean_npp_gC_m2_yr": float(
                            np.mean([row["npp_gC_m2_yr"] for row in final_cycle])
                        ),
                        "alive_year50": bool(group[-1]["tlai"] > 0.05),
                    }
                )
    return summary


def plot_moss(rows: list[dict], output: Path) -> None:
    fig, axes = plt.subplots(3, 2, figsize=(13, 11), sharex=True)
    for row_index, (top, top_name) in enumerate(TOPOUNITS.items()):
        for member, source in SOURCE_IDS.items():
            group = sorted(
                [
                    row
                    for row in rows
                    if row["member"] == member
                    and row["topounit"] == top
                    and row["pft"] == 18
                ],
                key=lambda row: row["year"],
            )
            axes[row_index, 0].plot(
                [row["year"] for row in group],
                [row["tlai"] for row in group],
                color=COLORS[member],
                label=f"g{member:05d} (source {source})",
            )
            axes[row_index, 1].plot(
                [row["year"] for row in group],
                [row["npp_gC_m2_yr"] for row in group],
                color=COLORS[member],
                label=f"g{member:05d} (source {source})",
            )
        axes[row_index, 0].set_ylabel(f"{top_name}\nMoss TLAI")
        axes[row_index, 1].set_ylabel(f"{top_name}\nMoss NPP (g C m$^{{-2}}$ yr$^{{-1}}$)")
        for axis in axes[row_index]:
            axis.axvline(10, color="0.35", linestyle="--", linewidth=0.9)
            axis.axhline(0, color="0.4", linewidth=0.6)
            axis.grid(alpha=0.2)
    axes[0, 0].legend(frameon=False, fontsize=8)
    axes[-1, 0].set_xlabel("Accelerated-spinup year")
    axes[-1, 1].set_xlabel("Accelerated-spinup year")
    fig.suptitle("Selected LOWMOSS members under current paired multicanopy defaults")
    fig.tight_layout()
    fig.savefig(output, dpi=180)
    plt.close(fig)


def plot_endpoint(summary: list[dict], output: Path) -> None:
    combinations = [
        ("Fen", "Moss"),
        ("Hollow", "Evergreen tree"),
        ("Hollow", "Deciduous tree"),
        ("Hollow", "Shrub"),
        ("Hollow", "Moss"),
        ("Hummock", "Evergreen tree"),
        ("Hummock", "Deciduous tree"),
        ("Hummock", "Shrub"),
        ("Hummock", "Moss"),
    ]
    labels = [f"{top}\n{pft}" for top, pft in combinations]
    fig, axes = plt.subplots(2, 1, figsize=(14, 8), sharex=True)
    width = 0.15
    x = np.arange(len(combinations), dtype=float)
    for offset, (member, source) in enumerate(SOURCE_IDS.items()):
        member_rows = {
            (row["topounit"], row["pft"]): row
            for row in summary
            if row["member"] == member
        }
        positions = x + (offset - 2) * width
        axes[0].bar(
            positions,
            [member_rows[key]["final9_mean_tlai"] for key in combinations],
            width,
            color=COLORS[member],
            label=f"g{member:05d} (source {source})",
        )
        axes[1].bar(
            positions,
            [member_rows[key]["final9_mean_npp_gC_m2_yr"] for key in combinations],
            width,
            color=COLORS[member],
        )
    axes[0].set_ylabel("Final-cycle mean TLAI")
    axes[1].set_ylabel("Final-cycle mean NPP\n(g C m$^{-2}$ yr$^{-1}$)")
    axes[1].set_xticks(x, labels, rotation=25, ha="right")
    axes[0].legend(frameon=False, ncol=3, fontsize=8)
    for axis in axes:
        axis.grid(axis="y", alpha=0.2)
    fig.suptitle("Years 42–50 mean PFT state by topounit")
    fig.tight_layout()
    fig.savefig(output, dpi=180)
    plt.close(fig)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ensemble-root", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)

    rows = []
    for member in SOURCE_IDS:
        files = sorted((args.ensemble_root / f"g{member:05d}").glob("*.elm.h1.*.nc"))
        if len(files) != 1:
            raise RuntimeError(f"g{member:05d}: expected one h1 file, found {files}")
        rows.extend(read_member(member, files[0]))
    rows.sort(key=lambda row: (row["member"], row["year"], row["topounit"], row["pft"]))
    summary = summarize(rows)
    write_csv(args.output_dir / "annual_pft_topounit.csv", rows)
    write_csv(args.output_dir / "final_cycle_summary.csv", summary)
    plot_moss(rows, args.output_dir / "moss_lai_npp_trajectories.png")
    plot_endpoint(summary, args.output_dir / "pft_topounit_final_cycle.png")

    for member, source in SOURCE_IDS.items():
        print(f"g{member:05d} (source {source})")
        for top in ("Fen", "Hollow", "Hummock"):
            row = next(
                item
                for item in summary
                if item["member"] == member and item["topounit"] == top and item["pft"] == "Moss"
            )
            print(
                f"  {top:8s} moss: TLAI50={row['year50_tlai']:.4g}, "
                f"NPP50={row['year50_npp_gC_m2_yr']:.3g}, "
                f"mean9 TLAI={row['final9_mean_tlai']:.4g}, "
                f"mean9 NPP={row['final9_mean_npp_gC_m2_yr']:.3g}, "
                f"alive={row['alive_year50']}"
            )


if __name__ == "__main__":
    main()
