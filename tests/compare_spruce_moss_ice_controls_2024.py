"""Compare paired mature-restart SPRUCE moss ice-limitation continuations."""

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
MOSS_PFT = 18
BOG_TOPS = (2, 3)


def read_treatment(root: Path, prefix: str, name: str, year: int):
    case = f"{prefix}_US-SPR_ICB20TRCNPRDCTCBC_{name}"
    path = root / case / "run" / f"{case}.elm.h1.{year}-01-01-00000.nc"
    with netCDF4.Dataset(path) as ds:
        v = ds.variables
        pft_type = np.asarray(v["pfts1d_itype_veg"][:])
        pft_top = np.asarray(v["pfts1d_topounit"][:])
        col_top = np.asarray(v["cols1d_topounit"][:])
        pft_indices = [int(np.flatnonzero((pft_type == MOSS_PFT) &
                                           (pft_top == top))[0]) for top in BOG_TOPS]
        col_indices = [int(np.flatnonzero(col_top == top)[0]) for top in BOG_TOPS]
        pft_weights = np.asarray(v["pfts1d_wtgcell"][pft_indices], dtype=float)
        col_weights = np.asarray(v["cols1d_wtgcell"][col_indices], dtype=float)
        bog_area = col_weights.sum()

        def moss(name):
            return np.ma.filled(v[name][:, pft_indices], np.nan).astype(float)

        def soil(name):
            return np.ma.filled(v[name][:, 0, col_indices], np.nan).astype(float)

        ice, liq = soil("SOILICE"), soil("SOILLIQ")
        return {
            "gpp": moss("GPP") * SECONDS_PER_DAY,
            "npp": moss("NPP") * SECONDS_PER_DAY,
            "mr": moss("MR") * SECONDS_PER_DAY,
            "tveg": moss("TV") - 273.15,
            "wc": moss("H2O_MOSS_WC"),
            "elai": moss("ELAI"),
            "tlai": moss("TLAI"),
            "par": moss("PARVEGLN"),
            "recharge": moss("QFLX_MOSS_SOIL") * SECONDS_PER_DAY,
            "snowdp": np.ma.filled(v["SNOWDP"][:, col_indices], np.nan),
            "fsno": np.ma.filled(v["FSNO"][:, col_indices], np.nan),
            "ice_fraction": ice / np.maximum(ice + liq, 1e-12),
            "tsoil": soil("TSOI") - 273.15,
            "pft_weights": pft_weights,
            "col_weights": col_weights,
            "bog_area": bog_area,
        }


def bogmean(data, name):
    return np.sum(data[name] * data["pft_weights"][None, :], axis=1) / data["bog_area"]


def mossmean(data, name):
    return np.sum(data[name] * data["pft_weights"][None, :], axis=1) / np.sum(
        data["pft_weights"])


def soilmean(data, name):
    return np.sum(data[name] * data["col_weights"][None, :], axis=1) / data["bog_area"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-root", type=Path, required=True)
    parser.add_argument("--prefix", default="MOSSICEC2024_20261022")
    parser.add_argument("--year", type=int, default=2024)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    cases = {name: read_treatment(args.run_root, args.prefix, name, args.year)
             for name in ("T0REF", "T0ICE", "T9REF", "T9ICE")}
    days = np.arange(1, len(cases["T0REF"]["gpp"]) + 1)
    spring = (days >= 60) & (days <= 120)
    rows = []
    for name, data in cases.items():
        gpp, npp, mr = (bogmean(data, field) for field in ("gpp", "npp", "mr"))
        ice = soilmean(data, "ice_fraction")
        snow = soilmean(data, "snowdp")
        tveg = mossmean(data, "tveg")
        par = mossmean(data, "par")
        exposed = np.sum(data["elai"] * data["pft_weights"], axis=1) / np.maximum(
            np.sum(data["tlai"] * data["pft_weights"], axis=1), 1e-12)
        for season, selection in (("spring", spring), ("year", np.ones(len(days), dtype=bool))):
            rows.append({
                "case": name,
                "period": season,
                "moss_gpp_gC_m2_bog": float(np.nansum(gpp[selection])),
                "moss_npp_gC_m2_bog": float(np.nansum(npp[selection])),
                "moss_mr_gC_m2_bog": float(np.nansum(mr[selection])),
                "gpp_with_topsoil_ice_gC_m2_bog": float(np.nansum(
                    gpp[selection & (ice > 0.01)])),
                "gpp_when_exposed_lt_10pct_gC_m2_bog": float(np.nansum(
                    gpp[selection & (exposed < 0.1)])),
                "gpp_when_moss_below_0C_gC_m2_bog": float(np.nansum(
                    gpp[selection & (tveg < 0.0)])),
                "gpp_when_moss_below_2C_gC_m2_bog": float(np.nansum(
                    gpp[selection & (tveg < 2.0)])),
                "first_gpp_day": int(np.flatnonzero(gpp > 0.01)[0] + 1),
                "first_snow_below_1cm_day": int(np.flatnonzero(snow < 0.01)[0] + 1),
                "mean_topsoil_ice_fraction": float(np.nanmean(ice[selection])),
                "mean_snow_depth_m": float(np.nanmean(snow[selection])),
                "mean_exposed_lai_fraction": float(np.nanmean(exposed[selection])),
                "mean_moss_tveg_C": float(np.nanmean(tveg[selection])),
                "mean_moss_par": float(np.nanmean(par[selection])),
            })
    with (args.output_dir / "moss_ice_controls_summary.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)

    fig, axes = plt.subplots(4, 2, figsize=(13, 10), sharex=True)
    for j, prefix in enumerate(("T0", "T9")):
        ref, gated = cases[prefix + "REF"], cases[prefix + "ICE"]
        axes[0, j].plot(days, bogmean(ref, "gpp"), label="Reference", color="tab:green")
        axes[0, j].plot(days, bogmean(gated, "gpp"), label="Ice fraction", color="tab:orange")
        axes[0, j].set_ylabel("Moss GPP\n(g C m$^{-2}$ bog d$^{-1}$)")
        axes[0, j].legend(frameon=False)
        axes[0, j].set_title(prefix + " (same mature restart)")
        axes[1, j].plot(days, soilmean(ref, "ice_fraction"), color="tab:blue")
        axes[1, j].set_ylabel("Topsoil ice fraction")
        axes[1, j].set_ylim(0, 1)
        axes[2, j].plot(days, soilmean(ref, "snowdp"), color="tab:purple")
        axes[2, j].set_ylabel("Snow depth (m)")
        axes[3, j].plot(days, mossmean(ref, "tveg"), color="tab:red")
        axes[3, j].axhline(0, color="0.4", lw=0.7)
        axes[3, j].set_ylabel("Moss T (°C)")
        axes[3, j].set_xlabel(f"Day of year, {args.year}")
    for ax in axes.flat:
        ax.set_xlim(1, 170)
        ax.grid(alpha=0.2)
    fig.tight_layout()
    fig.savefig(args.output_dir / "moss_ice_controls_spring.png", dpi=170)
    plt.close(fig)


if __name__ == "__main__":
    main()
