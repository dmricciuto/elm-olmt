"""Score the ambient-only SPRUCE SP hydrology ensemble against hollow WT data."""

from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from olmt_diagnostics.spruce import read_hollow_water_table, read_water_table_observations


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-root", type=Path, required=True)
    parser.add_argument("--case-prefix", required=True)
    parser.add_argument("--observations", type=Path, required=True)
    parser.add_argument("--parm-list", type=Path, required=True)
    parser.add_argument("--samples", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)

    names = [line.split()[0] for line in args.parm_list.read_text().splitlines()
             if line.strip() and not line.startswith("#")]
    first_sample = next(line for line in args.samples.read_text().splitlines()
                        if line.strip() and not line.lstrip().startswith("#"))
    samples = np.loadtxt(args.samples, delimiter="," if "," in first_sample else None)
    if samples.ndim != 2 or samples.shape[1] != len(names):
        raise RuntimeError("Ensemble sample columns do not match parameter list")
    obs = read_water_table_observations(args.observations, 2015, 2023)
    obs = obs[["date", "TAMB"]].rename(columns={"TAMB": "observed_m"})

    daily = {}
    common_dates = None
    for i in range(1, len(samples) + 1):
        run_dir = args.run_root / f"{args.case_prefix}_TAMB" / f"g{i:05d}"
        frame = read_hollow_water_table(run_dir, "TAMB", 2015, 2023)
        frame = frame.merge(obs, on="date", how="left")
        frame["member"] = i
        daily[i] = frame
        valid = set(frame.loc[~frame["soilice_present"]
                              & frame["model_wt_height_m"].notna()
                              & frame["observed_m"].notna(), "date"])
        common_dates = valid if common_dates is None else common_dates & valid
    if not common_dates:
        raise RuntimeError("No common observed, non-ice days across the ensemble")

    rows = []
    for i, frame in daily.items():
        matched = frame.loc[frame["date"].isin(common_dates)]
        difference = matched["model_wt_height_m"] - matched["observed_m"]
        drought = frame.loc[(frame["date"].dt.year == 2021)
                            & frame["date"].dt.month.between(5, 10)]
        drought_obs_min = drought["observed_m"].min()
        drought_model_min = drought["model_wt_height_m"].min()
        row = {
            "member": i,
            "matched_thawed_days": len(matched),
            "rmse_cm": 100 * np.sqrt(np.mean(difference**2)),
            "bias_cm": 100 * difference.mean(),
            "r_squared": matched["model_wt_height_m"].corr(matched["observed_m"]) ** 2,
            "model_mean_cm": 100 * matched["model_wt_height_m"].mean(),
            "observed_mean_cm": 100 * matched["observed_m"].mean(),
            "summer_2021_model_min_cm": 100 * drought_model_min,
            "summer_2021_observed_min_cm": 100 * drought_obs_min,
            "summer_2021_min_error_cm": 100 * (drought_model_min - drought_obs_min),
            "frozen_days": int(frame["soilice_present"].sum()),
        }
        row.update(dict(zip(names, samples[i - 1])))
        rows.append(row)
    metrics = pd.DataFrame(rows)
    metrics.to_csv(args.output_dir / "ambient_hollow_water_table_ensemble_metrics.csv", index=False)

    baseline = metrics.iloc[0]
    best_rmse = metrics.loc[metrics["rmse_cm"].idxmin()]
    best_drought = metrics.loc[metrics["summer_2021_min_error_cm"].abs().idxmin()]
    fig, (ax, scatter) = plt.subplots(2, 1, figsize=(12, 9),
                                     gridspec_kw={"height_ratios": [2, 1]})
    base_daily = daily[1]
    ax.fill_between(base_daily["date"], 0, 1,
                    where=base_daily["soilice_present"].to_numpy(dtype=bool),
                    transform=ax.get_xaxis_transform(), step="mid", color="0.85",
                    linewidth=0, label="Ice in baseline hollow")
    selected = ((int(baseline.member), "Baseline", "#2166ac"),
                (int(best_rmse.member), "Lowest RMSE", "#4d9221"),
                (int(best_drought.member), "Closest 2021 minimum", "#b2182b"))
    model_labels = set()
    for member, label, color in selected:
        if member in model_labels:
            continue
        model_labels.add(member)
        frame = daily[member]
        ax.plot(frame["date"], 100 * frame["model_wt_height_m"],
                linewidth=1.0, color=color, label=f"Member {member}: {label}")
    ax.plot(obs["date"], 100 * obs["observed_m"], color="black",
            linewidth=1.1, label="Observed ambient")
    ax.axhline(0, color="0.5", linewidth=0.6)
    ax.set_xlim(pd.Timestamp("2019-01-01"), pd.Timestamp("2024-01-01"))
    ax.set_ylabel("WT height above hollow (cm)")
    ax.set_title("SPRUCE ambient hollow water table, 2019–2023", loc="left")
    ax.grid(True, color="0.9", linewidth=0.6)
    ax.xaxis.set_major_locator(mdates.YearLocator())
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    ax.legend(frameon=False, loc="lower left")

    scatter.scatter(metrics["summer_2021_model_min_cm"], metrics["rmse_cm"],
                    c="0.55", s=40, label="Other members")
    for member, label, color in selected:
        point = metrics.loc[metrics["member"] == member].iloc[0]
        scatter.scatter([point["summer_2021_model_min_cm"]], [point["rmse_cm"]],
                        c=color, s=70, edgecolor="white", linewidth=0.5, zorder=3)
        scatter.annotate(str(member), (point["summer_2021_model_min_cm"],
                                         point["rmse_cm"]), xytext=(5, 5),
                         textcoords="offset points", fontsize=9)
    scatter.axvline(100 * obs.loc[(obs["date"].dt.year == 2021)
                                    & obs["date"].dt.month.between(5, 10),
                                    "observed_m"].min(),
                    color="black", linestyle="--", linewidth=1,
                    label="Observed 2021 minimum")
    scatter.set_xlabel("May–October 2021 minimum WT height (cm)")
    scatter.set_ylabel("2015–2023 thawed-day RMSE (cm)")
    scatter.set_title("Drought drawdown versus overall fit", loc="left")
    scatter.grid(True, color="0.9", linewidth=0.6)
    scatter.legend(frameon=False)
    fig.tight_layout()
    fig.savefig(args.output_dir / "ambient_hollow_water_table_ensemble.png", dpi=200)
    plt.close(fig)


if __name__ == "__main__":
    main()
