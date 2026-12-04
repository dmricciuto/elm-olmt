"""Summarize matched SPRUCE moss respiration-stress sensitivity cases."""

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
FLUXES = ("GPP", "NPP", "MR", "LEAF_MR", "FROOT_MR")


def read_year(root: Path, prefix: str, case_name: str, year: int):
    case = f"{prefix}_US-SPR_ICB20TRCNPRDCTCBC_{case_name}"
    path = root / case / "run" / f"{case}.elm.h1.{year}-01-01-00000.nc"
    with netCDF4.Dataset(path) as ds:
        var = ds.variables
        pft_type = np.asarray(var["pfts1d_itype_veg"][:])
        pft_top = np.asarray(var["pfts1d_topounit"][:])
        col_top = np.asarray(var["cols1d_topounit"][:])
        index = np.where((pft_type == 18) & np.isin(pft_top, (2, 3)))[0]
        bog_area = float(np.sum(var["cols1d_wtgcell"][np.isin(col_top, (2, 3))]))
        weights = np.asarray(var["pfts1d_wtgcell"][index], dtype=float)
        data = {name: np.ma.filled(var[name][:, index], np.nan).astype(float)
                for name in (*FLUXES, "TLAI", "H2O_MOSS_WC")}
        bog_pfts = np.where(np.isin(pft_top, (2, 3)))[0]
        all_npp = np.ma.filled(var["NPP"][:, bog_pfts], np.nan).astype(float)
        all_weights = np.asarray(var["pfts1d_wtgcell"][bog_pfts], dtype=float)
        all_types = pft_type[bog_pfts]
        group_npp = {}
        for group, select in (("total", np.ones(len(bog_pfts), dtype=bool)),
                              ("vascular", all_types != 18),
                              ("moss", all_types == 18)):
            group_npp[group] = float(np.nansum(all_npp[:, select] *
                                  all_weights[None, select]) * SECONDS_PER_DAY / bog_area)
        return data, weights, bog_area, group_npp


def bog_daily(values, weights, bog_area):
    return np.nansum(values * weights[None, :], axis=1) / bog_area


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-root", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--prefix", default="MOSSMR9Y_20261022")
    parser.add_argument("--treatment", choices=("T0", "T9"), default="T9")
    parser.add_argument("--start-year", type=int, default=2015)
    parser.add_argument("--end-year", type=int, default=2023)
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)

    rows = []
    last_year = {}
    for label, case in (("previous response", f"{args.treatment}OLDMR"),
                        ("separate leaf MR", f"{args.treatment}NEWMR")):
        for year in range(args.start_year, args.end_year + 1):
            values, weights, bog_area, group_npp = read_year(
                args.run_root, args.prefix, case, year)
            daily = {name: bog_daily(values[name], weights, bog_area) * SECONDS_PER_DAY
                     for name in FLUXES}
            wc = np.nansum(values["H2O_MOSS_WC"] * weights[None, :], axis=1) / weights.sum()
            lai = bog_daily(values["TLAI"], weights, bog_area)
            summer = np.arange(len(wc)) + 1
            summer = (summer >= 152) & (summer <= 243)
            row = {"case": label, "year": year,
                   "summer_moss_wc_g_g": float(np.nanmean(wc[summer])),
                   "mean_moss_lai_bog": float(np.nanmean(lai)),
                   "annual_total_npp_gC_m2_bog": group_npp["total"],
                   "annual_vascular_npp_gC_m2_bog": group_npp["vascular"]}
            for name in FLUXES:
                row[f"annual_{name.lower()}_gC_m2_bog"] = float(np.nansum(daily[name]))
                row[f"summer_{name.lower()}_gC_m2_bog"] = float(np.nansum(daily[name][summer]))
            rows.append(row)
            if year == args.end_year:
                last_year[label] = (daily, wc)

    with (args.output_dir / "moss_mr_pair_summary.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)

    fig, axes = plt.subplots(3, 1, figsize=(11, 9), sharex=True)
    colors = {"previous response": "tab:blue", "separate leaf MR": "tab:red"}
    for label, (daily, wc) in last_year.items():
        days = np.arange(1, len(wc) + 1)
        axes[0].plot(days, wc, label=label, color=colors[label])
        axes[1].plot(days, daily["LEAF_MR"], label=label, color=colors[label])
        axes[2].plot(days, daily["FROOT_MR"], label=label, color=colors[label])
    axes[0].axhline(2.49, color="0.5", linestyle=":", linewidth=1)
    axes[0].set_ylabel("Moss water (g/g dry mass)")
    axes[1].set_ylabel("Leaf MR\n(g C m$^{-2}$ bog d$^{-1}$)")
    axes[2].set_ylabel("Fine-root MR\n(g C m$^{-2}$ bog d$^{-1}$)")
    axes[0].legend(frameon=False)
    axes[2].set_xlabel(f"Day of year, {args.end_year}")
    for ax in axes:
        ax.set_xlim(120, 300)
        ax.grid(alpha=0.2)
    fig.tight_layout()
    fig.savefig(args.output_dir / "moss_mr_summer_components.png", dpi=170)
    plt.close(fig)

    fig, axes = plt.subplots(3, 1, figsize=(9, 8), sharex=True)
    for label in colors:
        subset = [row for row in rows if row["case"] == label]
        years = [row["year"] for row in subset]
        for ax, field in zip(axes, ("annual_npp_gC_m2_bog", "annual_mr_gC_m2_bog",
                                    "mean_moss_lai_bog")):
            ax.plot(years, [row[field] for row in subset], label=label,
                    color=colors[label], linewidth=2)
    axes[0].set_ylabel("Moss NPP\n(g C m$^{-2}$ bog yr$^{-1}$)")
    axes[1].set_ylabel("Moss MR\n(g C m$^{-2}$ bog yr$^{-1}$)")
    axes[2].set_ylabel("Moss TLAI (bog mean)")
    axes[0].legend(frameon=False)
    axes[2].set_xlabel("Treatment year")
    axes[2].set_xticks(range(args.start_year, args.end_year + 1))
    for ax in axes:
        ax.grid(alpha=0.2)
    fig.tight_layout()
    fig.savefig(args.output_dir / "moss_mr_annual_response.png", dpi=170)
    plt.close(fig)


if __name__ == "__main__":
    main()
