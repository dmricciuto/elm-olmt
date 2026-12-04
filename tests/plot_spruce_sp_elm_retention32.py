"""Summarize the 32-member ambient SPRUCE SP organic-retention screen."""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.stats import spearmanr

from olmt_diagnostics.spruce import read_hollow_water_table, read_water_table_observations


ROOT = Path(__file__).resolve().parents[1]
RUNS = Path("/output/e3sm_run/UQ/ensembles/SPRSP_ELMRET32_20261103_US-SPR_ICBELMBC_TAMB")
OUT = ROOT / "tmp/elm_retention32_20261103"
OBS = ROOT / "data/spruce/spruce079/spruce_daily_water_table_processed_20250408.nc"
MEMBERS = (1, 2, 15, 26)
LABELS = {1: "Current", 2: "Marcell fit", 15: "Member 15", 26: "Member 26"}
COLORS = {1: "#2166ac", 2: "#d95f02", 15: "#1b7837", 26: "#762a83"}


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    observations = read_water_table_observations(OBS, 2015, 2023)
    observations = observations[["date", "TAMB"]].rename(columns={"TAMB": "observed_m"})
    joined = observations.copy()
    for member in MEMBERS:
        data = read_hollow_water_table(RUNS / f"g{member:05d}", "TAMB", 2015, 2023)
        data = data[["date", "model_wt_height_m", "soilice_present"]].rename(columns={
            "model_wt_height_m": f"wt_{member}",
            "soilice_present": f"ice_{member}",
        })
        joined = joined.merge(data, on="date", how="inner")

    ice_columns = [f"ice_{member}" for member in MEMBERS]
    joined["any_ice"] = joined[ice_columns].any(axis=1)
    dates = joined.date.dt.year.between(2019, 2023)
    thawed = dates & ~joined.any_ice & joined.observed_m.notna()
    seven_days_apart = joined.date.diff(7).dt.days == 7
    no_ice_window = ~joined.any_ice.rolling(8, min_periods=8).max().fillna(1).astype(bool)
    observed_delta = 100 * joined.observed_m.diff(7)
    event = dates & seven_days_apart & no_ice_window & observed_delta.notna()
    recharge = event & (observed_delta >= 2)
    drawdown = event & (observed_delta <= -2)
    rows = []
    for member in MEMBERS:
        model = joined[f"wt_{member}"]
        error_cm = 100 * (model - joined.observed_m)
        delta_cm = 100 * model.diff(7)
        rows.append({
            "member": member,
            "common_thawed_days_2019_2023": int(thawed.sum()),
            "rmse_cm": float(np.sqrt(np.mean(error_cm[thawed] ** 2))),
            "bias_cm": float(error_cm[thawed].mean()),
            "recharge_events_7d": int(recharge.sum()),
            "recharge_model_mean_7d_cm": float(delta_cm[recharge].mean()),
            "recharge_observed_mean_7d_cm": float(observed_delta[recharge].mean()),
            "drawdown_events_7d": int(drawdown.sum()),
            "drawdown_model_mean_7d_cm": float(delta_cm[drawdown].mean()),
            "drawdown_observed_mean_7d_cm": float(observed_delta[drawdown].mean()),
        })
    pd.DataFrame(rows).to_csv(OUT / "selected_wt_metrics.csv", index=False)

    fig, axes = plt.subplots(2, 1, figsize=(13, 8), constrained_layout=True)
    for ax, start, end, title in (
        (axes[0], "2019-01-01", "2024-01-01", "Hollow water table, 2019–2023"),
        (axes[1], "2021-05-01", "2021-12-01", "2021 drawdown and recovery"),
    ):
        ax.fill_between(joined.date, 0, 1, where=joined.any_ice.to_numpy(dtype=bool),
                        transform=ax.get_xaxis_transform(), step="mid", color="0.9",
                        linewidth=0, label="Ice in selected hollow runs")
        for member in MEMBERS:
            ax.plot(joined.date, 100 * joined[f"wt_{member}"], color=COLORS[member],
                    lw=1.15, label=LABELS[member])
        ax.plot(joined.date, 100 * joined.observed_m, color="black", lw=1.25,
                label="Observed TAMB")
        ax.set_xlim(pd.Timestamp(start), pd.Timestamp(end))
        ax.set_ylabel("WT height above hollow (cm)")
        ax.set_title(title, loc="left")
        ax.axhline(0, color="0.5", lw=0.6)
        ax.grid(color="0.9", lw=0.6)
    axes[0].legend(loc="lower left", ncol=3, frameon=False)
    fig.savefig(OUT / "selected_hollow_wt.png", dpi=170)
    plt.close(fig)

    scores = pd.read_csv(OUT / "scores.csv")
    parameters = (
        ("peat_hydraulic_b_surface", "Surface retention exponent b"),
        ("peat_hydraulic_b_max", "Deep retention exponent b"),
        ("peat_hydraulic_sucsat_surface", "Surface air-entry suction (mm)"),
        ("peat_hydraulic_sucsat_deep", "Deep air-entry suction (mm)"),
    )
    fig, axes = plt.subplots(2, 2, figsize=(10, 7), constrained_layout=True)
    for ax, (column, xlabel) in zip(axes.flat, parameters):
        ax.scatter(scores[column], scores.score_cm, s=27, color="0.5", alpha=0.8)
        for member in MEMBERS:
            row = scores.loc[scores.member == member].iloc[0]
            ax.scatter(row[column], row.score_cm, s=62, color=COLORS[member],
                       edgecolor="white", lw=0.5, zorder=3, label=LABELS[member])
        r = spearmanr(scores[column], scores.score_cm).statistic
        ax.set_xlabel(xlabel)
        ax.set_ylabel("Combined WT score (cm; lower is better)")
        ax.set_title(f"Spearman r = {r:.2f}", loc="left")
        ax.grid(color="0.9", lw=0.6)
    axes.flat[0].legend(frameon=False, fontsize=8)
    fig.savefig(OUT / "parameter_score_scatter.png", dpi=170)
    plt.close(fig)
    print(pd.DataFrame(rows).to_string(index=False))
    print("Wrote plots to", OUT)


if __name__ == "__main__":
    main()
