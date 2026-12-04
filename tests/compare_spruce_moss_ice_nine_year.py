"""Compare the nine-year ice-limited SPRUCE T9 treatment to its parent run."""

from __future__ import annotations

import argparse
import csv
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import netCDF4
import numpy as np


SECONDS_PER_DAY = 86400.0
BOG_TOPOUNITS = (2, 3)
PFTS = {"moss": (18,), "shrubs": (14,), "trees": (3, 5)}
FIELDS = ("GPP", "NPP", "MR", "TLAI", "TOTVEGC", "H2O_MOSS_WC")
CASES = {
    "T9 reference": ("MOSSICE9YREF_20261022", "T9REF"),
    "T9 ice fraction": ("MOSSICE9Y_20261022", "T9.00"),
}


def annual_metrics(root: Path, prefix: str, treatment: str, year: int):
    case = f"{prefix}_US-SPR_ICB20TRCNPRDCTCBC_{treatment}"
    path = root / case / "run" / f"{case}.elm.h1.{year}-01-01-00000.nc"
    with netCDF4.Dataset(path) as ds:
        var = ds.variables
        pft_types = np.asarray(var["pfts1d_itype_veg"][:])
        pft_topounits = np.asarray(var["pfts1d_topounit"][:])
        col_topounits = np.asarray(var["cols1d_topounit"][:])
        col_index = np.isin(col_topounits, BOG_TOPOUNITS)
        bog_area = float(np.sum(var["cols1d_wtgcell"][col_index]))
        pft_weights = np.asarray(var["pfts1d_wtgcell"][:], dtype=float)
        result = {}
        for group, types in PFTS.items():
            index = np.isin(pft_types, types) & np.isin(pft_topounits, BOG_TOPOUNITS)
            weights = pft_weights[index]
            for field in FIELDS:
                values = np.ma.filled(var[field][:, index], np.nan).astype(float)
                bog_daily = np.nansum(values * weights[None, :], axis=1) / bog_area
                if field in ("GPP", "NPP", "MR"):
                    result[f"{group}_{field.lower()}_gC_m2_bog_yr"] = float(
                        np.nansum(bog_daily) * SECONDS_PER_DAY
                    )
                else:
                    result[f"{group}_{field.lower()}_bogmean"] = float(
                        np.nanmean(bog_daily)
                    )
        return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-root", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)

    rows = []
    for label, (prefix, treatment) in CASES.items():
        for year in range(2015, 2024):
            rows.append({"case": label, "year": year,
                         **annual_metrics(args.run_root, prefix, treatment, year)})
    output = args.output_dir / "moss_ice_nine_year_comparison.csv"
    with output.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)

    fig, axes = plt.subplots(3, 1, figsize=(10, 9), sharex=True)
    plot_fields = (
        ("moss_npp_gC_m2_bog_yr", "Moss NPP (g C m$^{-2}$ bog yr$^{-1}$)"),
        ("moss_tlai_bogmean", "Moss TLAI (bog-area mean)"),
        ("shrubs_npp_gC_m2_bog_yr", "Shrub NPP (g C m$^{-2}$ bog yr$^{-1}$)"),
    )
    for ax, (field, ylabel) in zip(axes, plot_fields):
        for option, style, color in (("reference", "--", "tab:blue"),
                                     ("ice fraction", "-", "tab:red")):
            label = f"T9 {option}"
            data = [row for row in rows if row["case"] == label]
            ax.plot([row["year"] for row in data], [row[field] for row in data],
                    label=label, color=color, linestyle=style, linewidth=2)
        ax.set_ylabel(ylabel)
        ax.grid(alpha=0.2)
    axes[0].legend(frameon=False)
    axes[-1].set_xlabel("Treatment year")
    axes[-1].set_xticks(range(2015, 2024))
    fig.tight_layout()
    fig.savefig(args.output_dir / "moss_ice_nine_year_comparison.png", dpi=170)
    plt.close(fig)


if __name__ == "__main__":
    main()
