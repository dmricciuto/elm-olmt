"""Compare the four vascular Ball-Berry slope tests in the 2021 drought."""

from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import xarray as xr

from olmt_diagnostics.spruce import read_water_table_observations


def read_member(run_root: Path, case_prefix: str, member: int) -> pd.DataFrame:
    run_dir = run_root / f"{case_prefix}_US-SPR_ICBELMBC_TAMB" / f"g{member:05d}"
    files = list(run_dir.glob("*.elm.h0.2021-01-01-00000.nc"))
    if len(files) != 1:
        raise RuntimeError(f"Expected one 2021 daily history file in {run_dir}")
    with xr.open_dataset(files[0], decode_times=False) as ds:
        if ds.sizes["time"] != 365:
            raise RuntimeError(f"Expected 365 days in {files[0]}")
        evap = sum(ds[var].values[:, :3] for var in ("QVEGT", "QVEGE", "QSOIL"))
        bog_evap = (0.34 * evap[:, 1] + 0.66 * evap[:, 2]) * 86400.0
        bog_trans = (
            0.34 * ds["QVEGT"].values[:, 1]
            + 0.66 * ds["QVEGT"].values[:, 2]
        ) * 86400.0
        frame = pd.DataFrame(
            {
                "date": pd.date_range("2021-01-01", periods=365),
                "member": member,
                "bog_et_mm_day": bog_evap,
                "bog_trans_mm_day": bog_trans,
                "hollow_wt_height_m": -ds["ZWT"].values[:, 1]
                + ds["H2OSFC"].values[:, 1] / 1000.0,
                # Moss is 25% of the hollow PFT area in this prescribed-PFT case.
                "moss_water_ratio_g_g": ds["H2O_MOSS_INTER"].values[:, 1] / 0.25,
                "moss_soil_uptake_mm_day": ds["QFLX_MOSS_SOIL"].values[:, 1]
                * 86400.0,
                "topsoil_water_fraction": ds["H2OSOI"].values[:, 0, 1],
            }
        )
    return frame


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-root", type=Path, required=True)
    parser.add_argument("--case-prefix", default="SPRSPMBB4_20261026")
    parser.add_argument("--observations", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)

    factors = {1: 1.0, 2: 1.25, 3: 1.5, 4: 2.0}
    frames = {member: read_member(args.run_root, args.case_prefix, member)
              for member in factors}
    rows = []
    for member, frame in frames.items():
        july = frame.loc[frame["date"].dt.month == 7]
        july_aug = frame.loc[frame["date"].dt.month.isin((7, 8))]
        growing = frame.loc[frame["date"].dt.month.between(5, 10)]
        rows.append(
            {
                "member": member,
                "mbbopt_factor": factors[member],
                "july_bog_et_mm_day": july["bog_et_mm_day"].mean(),
                "july_aug_bog_et_mm_day": july_aug["bog_et_mm_day"].mean(),
                "july_aug_bog_trans_mm_day": july_aug["bog_trans_mm_day"].mean(),
                "july_aug_moss_water_ratio_g_g": july_aug[
                    "moss_water_ratio_g_g"].mean(),
                "july_aug_hollow_moss_soil_uptake_mm_day": july_aug[
                    "moss_soil_uptake_mm_day"].mean(),
                "hollow_growing_season_min_wt_height_cm": 100.0 * growing[
                    "hollow_wt_height_m"].min(),
            }
        )
    summary = pd.DataFrame(rows)
    summary.to_csv(args.output_dir / "vascular_mbbopt_2021_summary.csv", index=False)

    obs = read_water_table_observations(args.observations, 2021, 2021)
    obs = obs.loc[obs["date"].dt.month.between(5, 10)]
    colors = ("#1b9e77", "#d95f02", "#7570b3", "#e7298a")
    fig, axes = plt.subplots(3, 1, figsize=(10, 9), sharex=True)
    for (member, factor), color in zip(factors.items(), colors):
        frame = frames[member]
        dates = frame["date"]
        axes[0].plot(dates, frame["bog_et_mm_day"].rolling(7, center=True).mean(),
                     color=color, label=f"{factor:g}× vascular mbbopt")
        axes[1].plot(dates, 100.0 * frame["hollow_wt_height_m"], color=color)
        axes[2].plot(dates, frame["moss_water_ratio_g_g"].rolling(7, center=True).mean(),
                     color=color)
    axes[1].plot(obs["date"], 100.0 * obs["TAMB"], color="black",
                 linewidth=1.2, label="Observed ambient")
    axes[0].set_ylabel("Bog ET (mm day$^{-1}$)")
    axes[1].set_ylabel("Hollow WT height (cm)")
    axes[2].set_ylabel("Moss water (g g$^{-1}$ dry mass)")
    axes[2].set_xlabel("2021")
    axes[0].legend(frameon=False, ncol=2, loc="upper right")
    axes[1].legend(frameon=False, loc="lower left")
    for ax in axes:
        ax.set_xlim(pd.Timestamp("2021-05-01"), pd.Timestamp("2021-10-31"))
        ax.grid(color="0.88", linewidth=0.5)
    axes[2].xaxis.set_major_locator(mdates.MonthLocator())
    axes[2].xaxis.set_major_formatter(mdates.DateFormatter("%b"))
    fig.suptitle("SPRUCE SP sensitivity: vascular stomatal slope, 2021 drought")
    fig.tight_layout()
    fig.savefig(args.output_dir / "vascular_mbbopt_et_wt_moss_2021.png", dpi=180)
    plt.close(fig)
    print(summary.to_string(index=False, float_format=lambda value: f"{value:.3f}"))


if __name__ == "__main__":
    main()
