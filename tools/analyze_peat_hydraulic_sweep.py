#!/usr/bin/env python3
"""Summarize the 2026-09-28 SPRUCE peat-hydraulic sensitivity sweep."""

from pathlib import Path
import csv
import glob

import matplotlib.pyplot as plt
import netCDF4
import numpy as np


RUN_ROOT = Path("/output/e3sm_run")
OUTDIR = Path("/code/elm-olmt/data/spruce/diagnostics/PEATHYD_SWEEP_20260928")
SECONDS_PER_YEAR = 365.0 * 86400.0
CASES = {
    "baseline (b12, K1e-4)": "PEATQ90_100AD10F_20260928_US-SPR_ICB1850CNPRDCTCBC",
    "bmax=8": "PEATHYD_B8_100AD10F_20260928_US-SPR_ICB1850CNPRDCTCBC",
    "bmax=6": "PEATHYD_B6_100AD10F_20260928_US-SPR_ICB1850CNPRDCTCBC",
    "Ksat,min=3e-4": "PEATHYD_K3E4_100AD10F_20260928_US-SPR_ICB1850CNPRDCTCBC",
    "Ksat,min=1e-3": "PEATHYD_K1E3_100AD10F_20260928_US-SPR_ICB1850CNPRDCTCBC",
}


def read_case(case):
    pattern = str(RUN_ROOT / case / "run" / f"{case}.elm.h3.00*.nc")
    files = [Path(p) for p in sorted(glob.glob(pattern))]
    files = [p for p in files if 12 <= int(p.name.split(".h3.")[1][:4]) <= 18]
    if len(files) != 7:
        raise RuntimeError(f"Expected seven complete years for {case}, found {len(files)}")

    output = {name: [] for name in (
        "time", "ZWT", "H2OSFC", "PEAT_ACROTELM_DEPTH", "PEAT_ZWT_GS_P90",
        "NPP", "BTRAN", "MM_CH4_PROD", "MM_CH4_OXID", "MM_SURFACE_CH4_FLUX",
    )}
    col_weights = pft_weights = pft_topounit = None
    for path in files:
        with netCDF4.Dataset(path) as ds:
            if col_weights is None:
                col_weights = np.asarray(ds["cols1d_wtgcell"][:3], dtype=float)
                pft_weights = np.asarray(ds["pfts1d_wtgcell"][:], dtype=float)
                pft_topounit = np.asarray(ds["pfts1d_topounit"][:], dtype=int)
            dates = netCDF4.num2date(
                ds["time"][:], ds["time"].units,
                calendar=getattr(ds["time"], "calendar", "noleap"),
                only_use_cftime_datetimes=True,
            )
            output["time"].extend(dates)
            for name in output:
                if name != "time":
                    if name in ds.variables:
                        output[name].append(np.asarray(ds[name][:], dtype=float))
                    elif name == "BTRAN":
                        output[name].append(np.full((len(dates), len(pft_weights)), np.nan))
                    else:
                        raise KeyError(f"{name} not found in {path}")
    for name in output:
        if name != "time":
            output[name] = np.concatenate(output[name], axis=0)
    output["time"] = np.asarray(output["time"], dtype=object)
    output["col_weights"] = col_weights
    output["pft_weights"] = pft_weights
    output["pft_topounit"] = pft_topounit
    return output


def summarize(label, data):
    dates = data["time"]
    month = np.asarray([d.month for d in dates])
    gs = (month >= 4) & (month <= 11)
    wth = -data["ZWT"][:, :3] + data["H2OSFC"][:, :3] / 1000.0
    bog_weights = data["col_weights"][1:3]
    bog_weights = bog_weights / bog_weights.sum()
    pft_mask = (data["pft_topounit"] == 2) | (data["pft_topounit"] == 3)
    pft_weights = data["pft_weights"][pft_mask]
    pft_weights = pft_weights / pft_weights.sum()

    row = {"case": label}
    for index, name in ((1, "hollow"), (2, "hummock")):
        row[f"{name}_apr_nov_mean_wth_cm"] = 100.0 * np.mean(wth[gs, index])
        row[f"{name}_apr_nov_p10_wth_cm"] = 100.0 * np.percentile(wth[gs, index], 10.0)
        row[f"{name}_acrotelm_cm"] = 100.0 * np.mean(data["PEAT_ACROTELM_DEPTH"][gs, index])
        row[f"{name}_gs_p90_depth_cm"] = 100.0 * np.mean(data["PEAT_ZWT_GS_P90"][gs, index])

    row["bog_npp_gC_m2_yr"] = (
        np.mean(np.sum(data["NPP"][:, pft_mask] * pft_weights[None, :], axis=1))
        * SECONDS_PER_YEAR
    )
    row["bog_btran"] = np.mean(
        np.sum(data["BTRAN"][:, pft_mask] * pft_weights[None, :], axis=1)
    )
    for name, out_name, factor in (
        ("MM_CH4_PROD", "ch4_prod_gC_m2_yr", SECONDS_PER_YEAR),
        ("MM_CH4_OXID", "ch4_oxid_gC_m2_yr", SECONDS_PER_YEAR),
        ("MM_SURFACE_CH4_FLUX", "ch4_flux_gC_m2_yr", 1000.0 * SECONDS_PER_YEAR),
    ):
        bog = np.sum(data[name][:, 1:3] * bog_weights[None, :], axis=1)
        row[out_name] = np.mean(bog) * factor
    row["dates"] = dates
    row["wth"] = wth
    return row


def main():
    OUTDIR.mkdir(parents=True, exist_ok=True)
    rows = [summarize(label, read_case(case)) for label, case in CASES.items()]
    csv_rows = [{k: v for k, v in row.items() if k not in ("dates", "wth")} for row in rows]
    with (OUTDIR / "peat_hydraulic_sweep_summary.csv").open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(csv_rows[0]))
        writer.writeheader()
        writer.writerows(csv_rows)

    colors = plt.cm.viridis(np.linspace(0.1, 0.9, len(rows)))
    fig, axes = plt.subplots(2, 2, figsize=(12, 8), constrained_layout=True)
    for row, color in zip(rows, colors):
        # The selected h3 stream is daily for these cases; derive records per
        # year from the seven complete files rather than assuming a cadence.
        x = np.arange(len(row["dates"])) / (len(row["dates"]) / 7.0)
        axes[0, 0].plot(x, 100.0 * row["wth"][:, 1], lw=0.65, color=color, label=row["case"])
        axes[0, 1].plot(x, 100.0 * row["wth"][:, 2], lw=0.65, color=color, label=row["case"])
    for ax, title in zip(axes[0], ("Hollow", "Hummock")):
        ax.axhline(0.0, color="0.4", lw=0.8)
        ax.set(title=f"{title} water-table height", xlabel="Final-spinup year", ylabel="Height relative to surface (cm)")
        ax.grid(alpha=0.2)
    axes[0, 0].legend(fontsize=8, ncol=2)

    x = np.arange(len(rows))
    width = 0.35
    axes[1, 0].bar(x - width / 2, [r["hollow_acrotelm_cm"] for r in rows], width, label="Hollow")
    axes[1, 0].bar(x + width / 2, [r["hummock_acrotelm_cm"] for r in rows], width, label="Hummock")
    axes[1, 0].set(ylabel="Mean diagnosed acrotelm depth (cm)", xticks=x,
                   xticklabels=[r["case"] for r in rows])
    axes[1, 0].tick_params(axis="x", rotation=25)
    axes[1, 0].legend()
    axes[1, 0].grid(axis="y", alpha=0.2)

    axes[1, 1].bar(x - width / 2, [r["bog_npp_gC_m2_yr"] for r in rows], width, label="NPP")
    axes[1, 1].bar(x + width / 2, [r["ch4_prod_gC_m2_yr"] for r in rows], width, label="CH4 production")
    axes[1, 1].set(ylabel="g C m$^{-2}$ yr$^{-1}$", xticks=x,
                   xticklabels=[r["case"] for r in rows])
    axes[1, 1].tick_params(axis="x", rotation=25)
    axes[1, 1].legend()
    axes[1, 1].grid(axis="y", alpha=0.2)
    fig.suptitle("SPRUCE peat hydraulic sensitivity: final-spinup years 12–18")
    fig.savefig(OUTDIR / "peat_hydraulic_sweep.png", dpi=180)

    for row in csv_rows:
        print(row)


if __name__ == "__main__":
    main()
