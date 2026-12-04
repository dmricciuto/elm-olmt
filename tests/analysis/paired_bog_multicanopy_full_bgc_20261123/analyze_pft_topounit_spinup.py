#!/usr/bin/env python3
"""Plot annual LAI and NPP by PFT and topounit for a SPRUCE spinup chain."""

from __future__ import annotations

import argparse
import csv
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import netCDF4
import numpy as np


PFT_NAMES = {
    3: "Evergreen tree",
    5: "Deciduous tree",
    14: "Deciduous shrub",
    18: "Moss",
}
TOPOUNIT_NAMES = {1: "Fen", 2: "Hollow", 3: "Hummock"}
COLORS = {
    3: "#1b7837",
    5: "#5aae61",
    14: "#d95f02",
    18: "#7b3294",
}
SECONDS_PER_DAY = 86400.0


def _values(variable) -> np.ndarray:
    return np.ma.filled(np.ma.asarray(variable[:], dtype=float), np.nan)


def read_history(paths: list[Path], stage: str) -> list[dict[str, float | int | str]]:
    rows: list[dict[str, float | int | str]] = []
    for path in sorted(paths):
        with netCDF4.Dataset(path) as dataset:
            if dataset.dimensions["time"].size == 0:
                continue
            pft_type = np.asarray(dataset["pfts1d_itype_veg"][:], dtype=int)
            topounit = np.asarray(dataset["pfts1d_topounit"][:], dtype=int)
            bgc_active = np.asarray(dataset["pfts1d_bgc_active"][:], dtype=int) > 0
            bgc_weight = _values(dataset["pfts1d_bgc_wtcol"])
            npp = _values(dataset["NPP"])
            lai = _values(dataset["TLAI"])
            bounds = _values(dataset["time_bounds"])
            interval_starts = netCDF4.num2date(
                bounds[:, 0],
                units=dataset["time"].units,
                calendar=getattr(dataset["time"], "calendar", "noleap"),
            )

            for time_index, interval_start in enumerate(interval_starts):
                interval_days = float(bounds[time_index, 1] - bounds[time_index, 0])
                if interval_days < 300.0:
                    continue
                for top_index, top_name in TOPOUNIT_NAMES.items():
                    for pft_index, pft_name in PFT_NAMES.items():
                        select = np.flatnonzero(
                            bgc_active
                            & (bgc_weight > 0.0)
                            & (topounit == top_index)
                            & (pft_type == pft_index)
                        )
                        if select.size == 0:
                            continue
                        if select.size != 1:
                            raise ValueError(
                                f"Expected one slot for topounit={top_index}, "
                                f"PFT={pft_index}; found {select.tolist()} in {path}"
                            )
                        slot = int(select[0])
                        rows.append(
                            {
                                "stage": stage,
                                "calendar_year": int(interval_start.year),
                                "interval_days": interval_days,
                                "topounit": top_index,
                                "topounit_name": top_name,
                                "pft": pft_index,
                                "pft_name": pft_name,
                                "bgc_wtcol": float(bgc_weight[slot]),
                                "tlai": float(lai[time_index, slot]),
                                "npp_gC_m2_yr": float(
                                    npp[time_index, slot] * interval_days * SECONDS_PER_DAY
                                ),
                            }
                        )
    return rows


def latest_summary(rows: list[dict[str, float | int | str]], years: int = 10):
    stage = "final" if any(row["stage"] == "final" for row in rows) else "ad"
    stage_rows = [row for row in rows if row["stage"] == stage]
    if not stage_rows:
        return []
    last_year = max(int(row["calendar_year"]) for row in stage_rows)
    selected = [
        row
        for row in stage_rows
        if int(row["calendar_year"]) > last_year - years
    ]
    summary = []
    for top_index, top_name in TOPOUNIT_NAMES.items():
        for pft_index, pft_name in PFT_NAMES.items():
            group = [
                row
                for row in selected
                if row["topounit"] == top_index and row["pft"] == pft_index
            ]
            if not group:
                continue
            lai = np.asarray([row["tlai"] for row in group], dtype=float)
            npp = np.asarray([row["npp_gC_m2_yr"] for row in group], dtype=float)
            summary.append(
                {
                    "stage": stage,
                    "topounit": top_name,
                    "pft": pft_name,
                    "years": len(group),
                    "mean_tlai": float(np.nanmean(lai)),
                    "last_tlai": float(lai[-1]),
                    "mean_npp_gC_m2_yr": float(np.nanmean(npp)),
                    "last_npp_gC_m2_yr": float(npp[-1]),
                    "alive_last_year": bool(lai[-1] > 0.05),
                }
            )
    return summary


def write_csv(path: Path, rows: list[dict]) -> None:
    if not rows:
        return
    with path.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def plot(rows: list[dict], path: Path) -> None:
    stages = []
    for stage in ("ad", "final"):
        stage_rows = [row for row in rows if row["stage"] == stage]
        if not stage_rows:
            continue
        years = sorted({int(row["calendar_year"]) for row in stage_rows})
        stages.append((stage, min(years), max(years)))

    fig, axes = plt.subplots(3, 2, figsize=(13, 11), sharex=True)
    for row_index, (top_index, top_name) in enumerate(TOPOUNIT_NAMES.items()):
        for pft_index, pft_name in PFT_NAMES.items():
            group = sorted(
                [
                    row
                    for row in rows
                    if row["topounit"] == top_index and row["pft"] == pft_index
                ],
                key=lambda row: int(row["chain_year"]),
            )
            if not group:
                continue
            x = [int(row["chain_year"]) for row in group]
            axes[row_index, 0].plot(
                x,
                [float(row["tlai"]) for row in group],
                color=COLORS[pft_index],
                label=pft_name,
                linewidth=1.5,
            )
            axes[row_index, 1].plot(
                x,
                [float(row["npp_gC_m2_yr"]) for row in group],
                color=COLORS[pft_index],
                label=pft_name,
                linewidth=1.5,
            )
        axes[row_index, 0].set_ylabel(f"{top_name}\nannual mean TLAI")
        axes[row_index, 1].set_ylabel(f"{top_name}\nNPP (g C m$^{{-2}}$ yr$^{{-1}}$)")
        for axis in axes[row_index]:
            axis.axhline(0.0, color="0.4", linewidth=0.6)
            axis.grid(alpha=0.2)

    final_start = min(
        (int(row["chain_year"]) for row in rows if row["stage"] == "final"),
        default=None,
    )
    if final_start is not None:
        for axis in axes.flat:
            axis.axvline(final_start, color="black", linestyle="--", linewidth=1.0)
        axes[0, 0].text(
            final_start,
            1.02,
            "final spinup",
            transform=axes[0, 0].get_xaxis_transform(),
            ha="left",
            va="bottom",
            fontsize=9,
        )
    axes[0, 0].legend(ncol=2, frameon=False, fontsize=9)
    axes[-1, 0].set_xlabel("Model year")
    axes[-1, 1].set_xlabel("Model year")
    fig.suptitle("SPRUCE full BGC spinup: PFT state by topounit", fontsize=15)
    fig.tight_layout()
    fig.savefig(path, dpi=180)
    plt.close(fig)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ad", type=Path, nargs="+", required=True)
    parser.add_argument(
        "--final",
        type=Path,
        nargs="*",
        default=[],
        help="Final-spinup history files; may be omitted for an interim AD snapshot",
    )
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)

    rows = read_history(args.ad, "ad") + read_history(args.final, "final")
    if not rows:
        raise RuntimeError("No complete annual history records were found")
    ad_end = max(
        (int(row["calendar_year"]) for row in rows if row["stage"] == "ad"),
        default=0,
    )
    for row in rows:
        row["chain_year"] = int(row["calendar_year"]) + (
            ad_end if row["stage"] == "final" else 0
        )
    rows.sort(
        key=lambda row: (
            int(row["chain_year"]),
            int(row["topounit"]),
            int(row["pft"]),
        )
    )
    summary = latest_summary(rows)
    write_csv(args.output_dir / "annual_pft_topounit_lai_npp.csv", rows)
    write_csv(args.output_dir / "latest_10yr_pft_topounit_summary.csv", summary)
    plot(rows, args.output_dir / "pft_topounit_lai_npp_spinup.png")

    print(f"Latest 10-year means ({summary[0]['stage'] if summary else 'none'})")
    for row in summary:
        print(
            f"{row['topounit']:8s} {row['pft']:16s} "
            f"TLAI={row['mean_tlai']:6.2f} "
            f"NPP={row['mean_npp_gC_m2_yr']:7.1f} "
            f"alive={row['alive_last_year']}"
        )


if __name__ == "__main__":
    main()
