"""Compare the two 2026-11-03 SP organic-retention members with SPRUCE WT."""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from olmt_diagnostics.spruce import read_hollow_water_table, read_water_table_observations


ROOT = Path(__file__).resolve().parents[1]
RUNS = Path("/output/e3sm_run/UQ/ensembles/SPRSP_ELMRET2D_20261103_US-SPR_ICBELMBC_TAMB")
OUT = ROOT / "tmp/elm_retention_pair_20261103"
OBS = ROOT / "data/spruce/spruce079/spruce_daily_water_table_processed_20250408.nc"


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    obs = read_water_table_observations(OBS, 2015, 2023)
    obs = obs[["date", "TAMB"]].rename(columns={"TAMB": "observed_m"})
    labels = {1: "Current organic retention", 2: "Fitted organic retention"}
    colors = {1: "#2166ac", 2: "#d95f02"}
    frames = {}
    for member in (1, 2):
        run = RUNS / f"g{member:05d}"
        model = read_hollow_water_table(run, "TAMB", 2015, 2023)
        frames[member] = model.merge(obs, on="date", how="left")

    common = frames[1][["date", "observed_m", "soilice_present"]].rename(
        columns={"soilice_present": "ice1"})
    common = common.merge(frames[2][["date", "soilice_present"]].rename(
        columns={"soilice_present": "ice2"}), on="date", how="inner")
    common = common.loc[common.date.dt.year.between(2019, 2023)
                        & common.observed_m.notna() & ~common.ice1 & ~common.ice2]
    common_dates = set(common.date)
    rows = []
    for member, frame in frames.items():
        matched = frame.loc[frame.date.isin(common_dates)].copy()
        error_cm = 100 * (matched.model_wt_height_m - matched.observed_m)
        summer = frame.loc[(frame.date.dt.year == 2021)
                           & frame.date.dt.month.between(5, 10)]
        seven = frame[["date", "model_wt_height_m", "observed_m", "soilice_present"]].copy()
        seven["model_delta_cm"] = 100 * seven.model_wt_height_m.diff(7)
        seven["obs_delta_cm"] = 100 * seven.observed_m.diff(7)
        seven["seven_days_apart"] = seven.date.diff(7).dt.days == 7
        seven["ice_window"] = seven.soilice_present.rolling(8, min_periods=8).max().fillna(1).astype(bool)
        seven = seven.loc[seven.date.dt.year.between(2019, 2023)
                          & seven.seven_days_apart & ~seven.ice_window
                          & seven.model_delta_cm.notna() & seven.obs_delta_cm.notna()]
        recharge = seven.loc[seven.obs_delta_cm >= 2]
        drawdown = seven.loc[seven.obs_delta_cm <= -2]
        rows.append({
            "member": member,
            "common_thawed_days_2019_2023": len(matched),
            "rmse_cm": float(np.sqrt(np.mean(error_cm**2))),
            "bias_cm": float(error_cm.mean()),
            "r2": float(matched.model_wt_height_m.corr(matched.observed_m)**2),
            "2021_model_min_cm": float(100 * summer.model_wt_height_m.min()),
            "2021_observed_min_cm": float(100 * summer.observed_m.min()),
            "recharge_events_7d": len(recharge),
            "recharge_model_mean_7d_cm": float(recharge.model_delta_cm.mean()),
            "recharge_observed_mean_7d_cm": float(recharge.obs_delta_cm.mean()),
            "drawdown_events_7d": len(drawdown),
            "drawdown_model_mean_7d_cm": float(drawdown.model_delta_cm.mean()),
            "drawdown_observed_mean_7d_cm": float(drawdown.obs_delta_cm.mean()),
        })
    metrics = pd.DataFrame(rows)
    metrics.to_csv(OUT / "paired_retention_wt_metrics.csv", index=False)

    fig, axes = plt.subplots(2, 1, figsize=(13, 8), constrained_layout=True)
    base = frames[1]
    for ax, start, end, title in (
        (axes[0], "2019-01-01", "2024-01-01", "Hollow water table, 2019–2023"),
        (axes[1], "2021-05-01", "2021-12-01", "2021 drawdown and recovery"),
    ):
        ax.fill_between(base.date, 0, 1, where=base.soilice_present.to_numpy(dtype=bool),
                        transform=ax.get_xaxis_transform(), step="mid", color="0.9",
                        linewidth=0, label="Ice in current-profile hollow")
        for member, frame in frames.items():
            ax.plot(frame.date, 100 * frame.model_wt_height_m, color=colors[member],
                    lw=1.2, label=labels[member])
        ax.plot(obs.date, 100 * obs.observed_m, color="black", lw=1.2, label="Observed TAMB")
        ax.set_xlim(pd.Timestamp(start), pd.Timestamp(end))
        ax.set_ylabel("WT height above hollow (cm)")
        ax.set_title(title, loc="left")
        ax.axhline(0, color="0.5", lw=0.6)
        ax.grid(color="0.9", lw=0.6)
    axes[0].legend(loc="lower left", ncol=2, frameon=False)
    fig.savefig(OUT / "paired_retention_hollow_wt.png", dpi=170)
    plt.close(fig)
    print(metrics.to_string(index=False))
    print("Wrote", OUT / "paired_retention_hollow_wt.png")


if __name__ == "__main__":
    main()
