"""Rank and plot the 512-member SPRUCE SP retention/ET/runoff ensemble."""

from pathlib import Path
import argparse

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from netCDF4 import Dataset
from scipy.stats import spearmanr

from ensemble.spruce_sp_water_table.score_ambient_wt import score_member
from olmt_diagnostics.spruce import read_hollow_water_table, read_water_table_observations


ROOT = Path(__file__).resolve().parents[2]
CASE = "SPRSP_RETMBRUN512_20261103_US-SPR_ICBELMBC_TAMB"
SAMPLE_FILE = ROOT / "ensemble/spruce_sp_water_table/samples_SPRUCE_SP_elm_retention_hydro512_20261103.txt"
BASE_FILE = ROOT / "parameter_files/clm_params_SPRUCE_SP_elm_retention_base_20261103.nc"
OBS_FILE = ROOT / "data/spruce/spruce079/spruce_daily_water_table_processed_20250408.nc"
PARAMETERS = (
    "peat_hydraulic_b_surface", "peat_hydraulic_b_max",
    "peat_hydraulic_sucsat_surface", "peat_hydraulic_sucsat_deep",
    "vascular_mbbopt_factor", "surface_runoff_factor",
)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)

    samples = np.loadtxt(SAMPLE_FILE)
    with Dataset(BASE_FILE) as dataset:
        mbbopt_base = float(dataset.variables["mbbopt"][3])
        runoff_base = float(dataset.variables["qflx_h2osfc_surfrate"][:])
    effective = np.column_stack((samples[:, :4], samples[:, 4] / mbbopt_base,
                                 samples[:, 7] / runoff_base))
    observations = read_water_table_observations(OBS_FILE, 2015, 2023)
    observations = observations[["date", "TAMB"]].rename(columns={"TAMB": "observed_m"})
    case_dir = args.run_root / CASE
    rows = []
    failed = []
    for member, values in enumerate(effective, 1):
        run_dir = case_dir / f"g{member:05d}"
        try:
            metrics = score_member(run_dir, observations)
        except (OSError, RuntimeError, ValueError, KeyError) as error:
            failed.append((member, str(error)))
            continue
        rows.append({"member": member, **metrics, **dict(zip(PARAMETERS, values))})
    if not rows:
        raise RuntimeError("No completed members to score")
    scores = pd.DataFrame(rows).sort_values("score_cm")
    scores.to_csv(args.output / "ranked_scores.csv", index=False)
    pd.DataFrame(failed, columns=["member", "error"]).to_csv(
        args.output / "incomplete_members.csv", index=False)
    print(f"Scored {len(rows)} of {len(samples)} members; incomplete: {len(failed)}")
    print(scores.head(10)[["member", "score_cm", "training_thawed_rmse_cm",
                           "training_7day_change_rmse_cm", "summer_2021_model_min_cm",
                           "holdout_2022_2023_thawed_rmse_cm", *PARAMETERS]].to_string(index=False))

    fig, axes = plt.subplots(2, 3, figsize=(13, 7), constrained_layout=True)
    labels = ("Surface b", "Deep b", "Surface suction (mm)", "Deep suction (mm)",
              "Vascular mbbopt multiplier", "Surface-runoff multiplier")
    for ax, parameter, label in zip(axes.flat, PARAMETERS, labels):
        ax.scatter(scores[parameter], scores.score_cm, s=14, color="0.45", alpha=0.6)
        for member, color in ((1, "#2166ac"), (2, "#1b7837"),
                              (int(scores.iloc[0].member), "#d95f02")):
            row = scores.loc[scores.member == member].iloc[0]
            ax.scatter(row[parameter], row.score_cm, s=65, color=color, zorder=3,
                       label=f"Member {member}")
        correlation = spearmanr(scores[parameter], scores.score_cm).statistic
        ax.set_title(f"Spearman r = {correlation:.2f}", loc="left")
        ax.set_xlabel(label)
        ax.set_ylabel("WT score (cm; lower is better)")
        ax.grid(color="0.9", lw=0.6)
    axes.flat[0].legend(frameon=False, fontsize=8)
    fig.savefig(args.output / "parameter_score_scatter.png", dpi=170)
    plt.close(fig)

    selected = dict.fromkeys((1, 2, *scores.head(3).member.astype(int).tolist()))
    fig, axes = plt.subplots(2, 1, figsize=(13, 8), constrained_layout=True)
    frames = {}
    for member in selected:
        frame = read_hollow_water_table(case_dir / f"g{member:05d}", "TAMB", 2015, 2023)
        frames[member] = frame
        for ax in axes:
            ax.plot(frame.date, 100 * frame.model_wt_height_m, lw=1.1,
                    label=f"Member {member}")
    for ax, start, end in ((axes[0], "2019-01-01", "2024-01-01"),
                           (axes[1], "2021-05-01", "2021-12-01")):
        baseline = frames[1]
        ax.fill_between(baseline.date, 0, 1,
                        where=baseline.soilice_present.to_numpy(dtype=bool),
                        transform=ax.get_xaxis_transform(), step="mid", color="0.9",
                        linewidth=0, zorder=0, label="Ice in baseline hollow")
        ax.plot(observations.date, 100 * observations.observed_m, color="black", lw=1.2,
                label="Observed TAMB")
        ax.set_xlim(pd.Timestamp(start), pd.Timestamp(end))
        ax.set_ylabel("Hollow WT height (cm)")
        ax.axhline(0, color="0.5", lw=0.7)
        ax.grid(color="0.9", lw=0.6)
    axes[0].set_title("Hollow water table, 2019–2023", loc="left")
    axes[1].set_title("2021 drawdown and recovery", loc="left")
    axes[0].legend(frameon=False, ncol=3)
    fig.savefig(args.output / "best_hollow_water_tables.png", dpi=170)
    plt.close(fig)


if __name__ == "__main__":
    main()
