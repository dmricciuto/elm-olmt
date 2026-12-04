"""Diagnose Sphagnum spring GPP against upper-peat freeze/thaw state.

Reads existing daily ELM h1 files. Soil ice is a proxy for substrate freezing,
not a measurement of capitulum ice or snow burial. Outputs are diagnostic
counterfactual bounds, not model simulations.
"""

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
MOSS_PFT_TYPE = 18
TOP_NAMES = {2: "hollow", 3: "hummock"}


def read_case(root: Path, prefix: str, treatment: str, year: int):
    case = f"{prefix}_US-SPR_ICB20TRCNPRDCTCBC_{treatment}"
    path = root / case / "run" / f"{case}.elm.h1.{year}-01-01-00000.nc"
    with netCDF4.Dataset(path) as ds:
        variables = ds.variables
        pft_types = variables["pfts1d_itype_veg"][:]
        pft_tops = variables["pfts1d_topounit"][:]
        col_tops = variables["cols1d_topounit"][:]
        out = {}
        for top, name in TOP_NAMES.items():
            pfts = np.flatnonzero((pft_types == MOSS_PFT_TYPE) & (pft_tops == top))
            cols = np.flatnonzero(col_tops == top)
            if len(pfts) != 1 or len(cols) < 1:
                raise ValueError(f"Expected one moss PFT and column for {name}: {path}")
            p, c = int(pfts[0]), int(cols[0])
            ice = np.ma.filled(variables["SOILICE"][:, :4, c], np.nan)
            liq = np.ma.filled(variables["SOILLIQ"][:, :4, c], np.nan)
            tsoi = np.ma.filled(variables["TSOI"][:, :4, c], np.nan) - 273.15
            out[name] = {
                "gpp": np.ma.filled(variables["GPP"][:, p], np.nan) * SECONDS_PER_DAY,
                "wc": np.ma.filled(variables["H2O_MOSS_WC"][:, p], np.nan),
                "recharge": np.ma.filled(variables["QFLX_MOSS_SOIL"][:, p], np.nan)
                * SECONDS_PER_DAY,
                "ice": ice,
                "ice_fraction": ice / np.maximum(ice + liq, 1e-12),
                "tsoil": tsoi,
                "pft_weight": float(variables["pfts1d_wtgcell"][p]),
            }
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-root", type=Path, required=True)
    parser.add_argument("--prefix", default="M126S112FULL_20261022")
    parser.add_argument("--year", type=int, default=2023)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)

    rows = []
    fig, axes = plt.subplots(2, 2, figsize=(13, 7.5), sharex=True)
    for j, treatment in enumerate(("T0.00", "T9.00")):
        case = read_case(args.run_root, args.prefix, treatment, args.year)
        for i, name in enumerate(("hollow", "hummock")):
            data = case[name]
            days = np.arange(1, len(data["gpp"]) + 1)
            spring = (days >= 60) & (days <= 120)
            # Proxy criteria: first-layer ice present, or upper peat below 0 C.
            ice_present = data["ice"][..., 0] > 0.1
            ice_fraction = data["ice_fraction"][..., 0] > 0.1
            cold = data["tsoil"][..., 0] < 0.0
            gpp = data["gpp"]
            weight = data["pft_weight"]
            liquid_fraction = 1.0 - np.clip(data["ice_fraction"][:, 0], 0.0, 1.0)
            for label, selector in (
                ("all", spring),
                ("top-layer ice > 0.1 kg m-2", spring & ice_present),
                ("top-layer ice fraction > 0.1", spring & ice_fraction),
                ("top-layer Tsoil < 0 C", spring & cold),
                ("ice-free and thawed", spring & ~ice_present & ~cold),
            ):
                rows.append({
                    "treatment": treatment,
                    "topounit": name,
                    "condition": label,
                    "days": int(np.count_nonzero(selector)),
                    "gpp_gC_m2_pft": float(np.nansum(gpp[selector])),
                    "ice_scaled_gpp_gC_m2_pft": float(np.nansum(
                        gpp[selector] * liquid_fraction[selector])),
                    "gpp_gC_m2_cell": float(np.nansum(gpp[selector]) * weight),
                    "mean_moss_wc": float(np.nanmean(data["wc"][selector]))
                    if np.any(selector) else np.nan,
                    "recharge_mm_pft": float(np.nansum(data["recharge"][selector])),
                })
            ax = axes[i, j]
            ax.plot(days, gpp, color="tab:green", lw=1.4, label="Moss GPP")
            ax.plot(days, gpp * liquid_fraction, color="tab:orange", lw=1.0,
                    label="Offline ice-scaled GPP")
            ax.fill_between(days, 0, gpp, where=ice_present, color="tab:blue",
                            alpha=0.26, label="Top-layer ice present")
            ax.set_xlim(55, 125)
            ax.set_ylabel("GPP (g C m$^{-2}$ PFT d$^{-1}$)")
            ax.set_title(f"{treatment} · {name}")
            ax2 = ax.twinx()
            ax2.plot(days, data["tsoil"][..., 0], color="tab:red", lw=0.9,
                     alpha=0.7, label="Top-layer soil T")
            ax2.axhline(0, color="0.4", lw=0.7)
            ax2.set_ylabel("Top-layer soil T (°C)")
            if i == 1:
                ax.set_xlabel(f"Day of year, {args.year}")
    fig.suptitle("SPRUCE moss spring GPP vs substrate ice (not capitulum ice)")
    fig.tight_layout()
    fig.savefig(args.output_dir / "spruce_moss_spring_ice_controls.png", dpi=170)
    plt.close(fig)

    with (args.output_dir / "spruce_moss_spring_ice_controls.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    main()
