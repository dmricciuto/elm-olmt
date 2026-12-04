"""Compare ambient SPRUCE water tables for the three-member SP hydrology smoke test."""

from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from olmt_diagnostics.spruce import (
    read_hollow_water_table,
    read_water_table_observations,
)


MEMBERS = (
    (1, "Reference JULES peat hydraulics", "#2166ac"),
    (2, "2× peat deep-drainage rate", "#b2182b"),
    (3, "Frozen-soil impedance exponent 10", "#4d9221"),
)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-root", type=Path, required=True)
    parser.add_argument("--case-prefix", required=True)
    parser.add_argument("--observations", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)

    observations = read_water_table_observations(args.observations, 2015, 2023)
    observed = observations[["date", "TAMB"]].rename(columns={"TAMB": "observed_m"})
    joined_by_member = {}
    for member, _, _ in MEMBERS:
        run_dir = args.run_root / f"{args.case_prefix}_TAMB" / f"g{member:05d}"
        model = read_hollow_water_table(run_dir, "TAMB", 2015, 2023)
        joined = model.merge(observed, on="date", how="left")
        joined["member"] = member
        joined_by_member[member] = joined

    matched_dates = None
    for joined in joined_by_member.values():
        dates = set(joined.loc[
            ~joined["soilice_present"]
            & joined["model_wt_height_m"].notna()
            & joined["observed_m"].notna(), "date"
        ])
        matched_dates = dates if matched_dates is None else matched_dates & dates
    if not matched_dates:
        raise RuntimeError("No shared non-ice days with ambient observations")

    fig, axes = plt.subplots(3, 1, figsize=(14, 10), sharex=True, sharey=True)
    metrics = []
    for ax, (member, label, color) in zip(axes, MEMBERS):
        joined = joined_by_member[member]
        valid = joined.loc[
            joined["date"].isin(matched_dates),
            ["model_wt_height_m", "observed_m"],
        ].dropna()
        difference = valid["model_wt_height_m"] - valid["observed_m"]
        rmse_cm = 100 * np.sqrt(np.mean(difference**2))
        bias_cm = 100 * difference.mean()
        r2 = valid["model_wt_height_m"].corr(valid["observed_m"]) ** 2
        metrics.append(
            {
                "member": member,
                "label": label,
                "matched_thawed_days": len(valid),
                "model_mean_cm": 100 * valid["model_wt_height_m"].mean(),
                "observed_mean_cm": 100 * valid["observed_m"].mean(),
                "bias_cm": bias_cm,
                "rmse_cm": rmse_cm,
                "r_squared": r2,
                "frozen_days": int(joined["soilice_present"].sum()),
            }
        )

        ax.fill_between(
            joined["date"], 0, 1,
            where=joined["soilice_present"].to_numpy(dtype=bool),
            transform=ax.get_xaxis_transform(), step="mid", color="0.85",
            linewidth=0, label="Model column contains ice",
        )
        ax.plot(joined["date"], joined["observed_m"] * 100,
                color="black", linewidth=1.0, label="Observed ambient")
        ax.plot(joined["date"], joined["model_wt_height_m"] * 100,
                color=color, linewidth=1.0, label="ELM")
        ax.axhline(0, color="0.45", linewidth=0.6)
        ax.text(0.01, 0.04,
                f"Shared thawed days: {len(valid)}   R²: {r2:.2f}   "
                f"RMSE: {rmse_cm:.1f} cm   Bias: {bias_cm:+.1f} cm\n"
                f"Mean model/obs: {100 * valid['model_wt_height_m'].mean():.1f}/"
                f"{100 * valid['observed_m'].mean():.1f} cm",
                transform=ax.transAxes, ha="left", va="bottom", fontsize=9,
                bbox={"facecolor": "white", "edgecolor": "0.8", "alpha": 0.9})
        ax.set_title(f"Member {member}: {label}", loc="left", fontsize=11)
        ax.set_ylabel("WT height above\nhollow (cm)")
        ax.grid(True, color="0.9", linewidth=0.6)
        ax.xaxis.set_major_locator(mdates.YearLocator())
        ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))

    axes[0].legend(loc="lower right", frameon=False, ncol=3)
    axes[-1].set_xlabel("Calendar year")
    fig.suptitle(
        "SPRUCE ambient hollow water table: prescribed-peat JULES ensemble vs observations\n"
        "ELM height = −ZWT + H2OSFC/1000; gray = ice in modeled hollow column",
        fontsize=13,
    )
    fig.tight_layout(rect=(0, 0, 1, 0.95))
    fig.savefig(args.output_dir / "ambient_hollow_water_table_vs_obs.png", dpi=200)
    plt.close(fig)
    pd.DataFrame(metrics).to_csv(args.output_dir / "ambient_hollow_water_table_metrics.csv", index=False)
    pd.concat(joined_by_member.values(), ignore_index=True).to_csv(
        args.output_dir / "ambient_hollow_water_table_daily.csv", index=False
    )


if __name__ == "__main__":
    main()
