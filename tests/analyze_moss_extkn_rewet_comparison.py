#!/usr/bin/env python3
"""Compare reference and extkn=0.15 SPRUCE rewetting spinups."""

from __future__ import annotations

import argparse
from pathlib import Path
import re

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
from netCDF4 import Dataset
import numpy as np
import pandas as pd


BOG_TOPOUNITS = (2, 3)
PFT_GROUPS = {
    "tree": (3, 5),
    "shrub": (14,),
    "moss": (18,),
    "total": (3, 5, 14, 18),
}
SECONDS_PER_DAY = 86400.0


def annual_rows(run_dir: Path, stage: str, offset: int, experiment: str) -> list[dict]:
    rows = []
    stream_lengths = {}
    for candidate in sorted(run_dir.glob("*.elm.h*.*.nc")):
        with Dataset(candidate) as dataset:
            variable = dataset.variables.get("NPP")
            if variable is not None and {"time", "pft"}.issubset(variable.dimensions):
                candidate_stream = candidate.name.split(".elm.", 1)[1].split(".", 1)[0]
                stream_lengths[candidate_stream] = max(
                    stream_lengths.get(candidate_stream, 0), variable.shape[0]
                )
    if not stream_lengths:
        return rows
    stream = max(stream_lengths, key=stream_lengths.get)

    for path in sorted(run_dir.glob(f"*.elm.{stream}.*.nc")):
        match = re.search(rf"\.{stream}\.(\d{{4}})-", path.name)
        if match is None:
            continue
        file_year = int(match.group(1))
        with Dataset(path) as dataset:
            if "NPP" not in dataset.variables:
                continue
            npp = np.ma.filled(dataset.variables["NPP"][:], np.nan).astype(float)
            if npp.ndim != 2:
                continue
            bounds = np.asarray(dataset.variables["time_bounds"][:], dtype=float)
            seconds = (bounds[:, 1] - bounds[:, 0]) * SECONDS_PER_DAY
            interval_days = seconds.sum() / SECONDS_PER_DAY
            if interval_days < 300.0:
                continue

            active = np.asarray(dataset.variables["pfts1d_active"][:], dtype=int)
            pft_type = np.asarray(dataset.variables["pfts1d_itype_veg"][:], dtype=int)
            topounit = np.asarray(dataset.variables["pfts1d_topounit"][:], dtype=int)
            weights = np.asarray(dataset.variables["pfts1d_wtgcell"][:], dtype=float)
            bog = (
                (active == 1)
                & np.isin(topounit, BOG_TOPOUNITS)
                & (weights > 0.0)
            )
            bog_area = weights[bog].sum()
            if bog_area <= 0.0:
                raise RuntimeError(f"No active hummock/hollow PFT area in {path}")

            row = {
                "experiment": experiment,
                "stage": stage,
                "model_year": offset + file_year - (1 if npp.shape[0] == 1 else 0),
                "days": interval_days,
            }
            for group, types in PFT_GROUPS.items():
                selected = bog & np.isin(pft_type, types)
                flux = np.nansum(npp[:, selected] * weights[selected], axis=1) / bog_area
                if npp.shape[0] == 1:
                    annual_npp = flux[0] * 365.0 * SECONDS_PER_DAY
                else:
                    annual_npp = np.nansum(flux * seconds)
                row[f"{group}_npp_gC_m2_yr"] = float(annual_npp)
            rows.append(row)
    return rows


def read_experiment(ad_dir: Path, final_dir: Path, experiment: str) -> pd.DataFrame:
    rows = annual_rows(ad_dir, "AD", 0, experiment)
    rows += annual_rows(final_dir, "final", 100, experiment)
    if not rows:
        raise RuntimeError(f"No daily PFT NPP histories found for {experiment}")
    return pd.DataFrame(rows).sort_values("model_year")


def make_plot(data: pd.DataFrame, output: Path) -> None:
    colors = {"extkn 0.30": "#4d4d4d", "extkn 0.15": "#0072b2"}
    fig, axes = plt.subplots(1, 2, figsize=(12, 5.1))
    for experiment, subset in data.groupby("experiment", sort=False):
        color = colors[experiment]
        axes[0].plot(
            subset["model_year"], subset["moss_npp_gC_m2_yr"],
            marker="o", markersize=3.5, linewidth=1.5, color=color,
            label=experiment,
        )
        axes[1].plot(
            subset["model_year"], subset["total_npp_gC_m2_yr"],
            marker="o", markersize=3.5, linewidth=1.5, color=color,
            label=experiment,
        )
    for axis in axes:
        axis.axvline(100.5, color="0.55", linestyle=":", linewidth=1.1)
        axis.grid(alpha=0.25)
        axis.set_xlabel("Model year")
        axis.legend(frameon=False)
    axes[0].set_ylabel("Moss NPP contribution (g C m⁻² bog yr⁻¹)")
    axes[0].set_title("Moss NPP")
    axes[1].set_ylabel("Total vegetation NPP (g C m⁻² bog yr⁻¹)")
    axes[1].set_title("Total NPP")
    fig.suptitle("SPRUCE moss light-extinction sensitivity: 100-year AD + 10-year final")
    fig.text(
        0.5, 0.015,
        "Hummock/hollow area-weighted contributions; auxiliary fen excluded. "
        "Dotted line marks the AD-to-final transition.",
        ha="center", fontsize=9, color="0.3",
    )
    fig.subplots_adjust(left=0.09, right=0.985, bottom=0.16, top=0.84, wspace=0.25)
    output.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output, dpi=200)
    plt.close(fig)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference-ad", type=Path, required=True)
    parser.add_argument("--reference-final", type=Path, required=True)
    parser.add_argument("--test-ad", type=Path, required=True)
    parser.add_argument("--test-final", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()

    data = pd.concat(
        [
            read_experiment(args.reference_ad, args.reference_final, "extkn 0.30"),
            read_experiment(args.test_ad, args.test_final, "extkn 0.15"),
        ],
        ignore_index=True,
    )
    args.output_dir.mkdir(parents=True, exist_ok=True)
    data.to_csv(args.output_dir / "moss_extkn_rewet_npp_annual.csv", index=False)
    make_plot(data, args.output_dir / "moss_extkn_rewet_npp_comparison.png")

    final = data[data["stage"] == "final"]
    columns = [f"{group}_npp_gC_m2_yr" for group in PFT_GROUPS]
    summary = final.groupby("experiment")[columns].agg(["mean", "std"])
    summary.to_csv(args.output_dir / "moss_extkn_rewet_npp_summary.csv")
    print(summary.to_string(float_format=lambda value: f"{value:.3f}"))


if __name__ == "__main__":
    main()
