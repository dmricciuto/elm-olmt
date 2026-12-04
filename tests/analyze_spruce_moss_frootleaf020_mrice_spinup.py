"""Compare SPRUCE reference and moss allocation/ice/respiration spinups."""

from __future__ import annotations

import argparse
import csv
import re
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import netCDF4
import numpy as np

SECONDS_PER_YEAR = 365.0 * 86400.0
PFT_NAMES = {3: "tree 3", 5: "tree 5", 14: "shrub", 18: "moss"}
CASES = {"reference": "M126FRHS112_20261022",
         "froot_leaf=0.2 + ice + leaf MR": "M126FR020MRICE_20261022"}


def read_case(run_root: Path, prefix: str, stage: str):
    suffix = ("ICB1850CNRDCTCBC_ad_spinup" if stage == "AD"
              else "ICB1850CNPRDCTCBC")
    case = f"{prefix}_US-SPR_{suffix}"
    rows = []
    for path in sorted((run_root / case / "run").glob("*.elm.h1.*.nc")):
        match = re.search(r"\.h1\.(\d{4})-", path.name)
        if not match:
            continue
        with netCDF4.Dataset(path) as ds:
            duration_years = float(np.diff(ds.variables["time_bounds"][:])[0]) / 365.0
            if duration_years < 0.5:
                continue
            year_end = int(match.group(1))
            pft_type = np.asarray(ds.variables["pfts1d_itype_veg"][:])
            pft_top = np.asarray(ds.variables["pfts1d_topounit"][:])
            active = np.asarray(ds.variables["pfts1d_active"][:]) > 0
            pft_weight = np.asarray(ds.variables["pfts1d_wtgcell"][:])
            col_top = np.asarray(ds.variables["cols1d_topounit"][:])
            col_weight = np.asarray(ds.variables["cols1d_wtgcell"][:])
            bog_area = float(col_weight[np.isin(col_top, (2, 3))].sum())
            bog = active & np.isin(pft_top, (2, 3))
            npp = np.ma.filled(ds.variables["NPP"][0, :], np.nan)
            gpp = np.ma.filled(ds.variables["GPP"][0, :], np.nan)
            lai = np.ma.filled(ds.variables["TLAI"][0, :], np.nan)
            for pft, name in PFT_NAMES.items():
                select = bog & (pft_type == pft)
                weights = pft_weight[select]
                rows.append({
                    "stage": stage,
                    "year_end": year_end + (100 if stage == "final" else 0),
                    "interval_years": duration_years,
                    "pft": pft,
                    "pft_name": name,
                    "gpp_gC_m2_bog_yr": float(np.nansum(gpp[select] * weights) / bog_area * SECONDS_PER_YEAR),
                    "npp_gC_m2_bog_yr": float(np.nansum(npp[select] * weights) / bog_area * SECONDS_PER_YEAR),
                    "lai_patch": float(np.nansum(lai[select] * weights) / weights.sum()),
                    "lai_bog": float(np.nansum(lai[select] * weights) / bog_area),
                })
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-root", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    rows = []
    for label, prefix in CASES.items():
        for stage in ("AD", "final"):
            rows.extend({"case": label, **row}
                        for row in read_case(args.run_root, prefix, stage))

    with (args.output_dir / "spinup_npp_lai_comparison.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)

    fig, axes = plt.subplots(2, 1, figsize=(10, 7), sharex=True)
    colors = {"reference": "tab:blue", "froot_leaf=0.2 + ice + leaf MR": "tab:orange"}
    for label in CASES:
        moss = [row for row in rows if row["case"] == label and row["pft"] == 18]
        x = [row["year_end"] - row["interval_years"] / 2 for row in moss]
        axes[0].plot(x, [row["npp_gC_m2_bog_yr"] for row in moss],
                     marker="o", label=label, color=colors[label])
        axes[1].plot(x, [row["lai_patch"] for row in moss],
                     marker="o", label=label, color=colors[label])
    axes[0].axhline(120, color="0.5", linestyle="--", linewidth=1, label="moss NPP target")
    for ax in axes:
        ax.axvline(25, color="0.6", linestyle=":", linewidth=1)
        ax.axvline(100, color="0.6", linestyle="-.", linewidth=1)
        ax.grid(alpha=0.25)
    axes[0].set_ylabel("Moss NPP\n(g C m$^{-2}$ bog yr$^{-1}$)")
    axes[1].set_ylabel("Moss patch LAI")
    axes[1].set_xlabel("Spinup year (AD 1–100, final 101–110)")
    axes[0].legend(frameon=False, fontsize=9)
    fig.tight_layout()
    fig.savefig(args.output_dir / "spinup_moss_npp_lai_comparison.png", dpi=180)
    plt.close(fig)

    for label in CASES:
        last = [row for row in rows if row["case"] == label and
                row["stage"] == "final" and row["year_end"] == 110]
        print(label)
        for row in last:
            print(f"  {row['pft_name']}: NPP={row['npp_gC_m2_bog_yr']:.1f}, "
                  f"GPP={row['gpp_gC_m2_bog_yr']:.1f}, "
                  f"patch LAI={row['lai_patch']:.2f}, bog LAI={row['lai_bog']:.2f}")


if __name__ == "__main__":
    main()
