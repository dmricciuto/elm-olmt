#!/usr/bin/env python3
"""Fit the SPRUCE Sphagnum shade experiment's measured net-light curves.

Source: Norby, Baxter, and Weston (2023), SPRUCE dataset spruce.106,
https://doi.org/10.25581/spruce.106/1961626. The published CSV excludes the
dark (Q=0) measurement, so inferred dark exchange is model dependent.
"""

from pathlib import Path
import argparse
import json

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.optimize import least_squares


def response(q, gross_max, half_saturation, dark_exchange):
    """Net CO2 exchange with a rectangular-hyperbola gross response."""
    return gross_max * q / (q + half_saturation) - dark_exchange


def fit_curve(frame):
    q = frame["Q"].to_numpy(dtype=float)
    y = frame["CO2_flux"].to_numpy(dtype=float)
    result = least_squares(
        lambda x: response(q, *x) - y,
        x0=(150.0, 70.0, 90.0),
        bounds=([0.0, 0.01, 0.0], [1000.0, 5000.0, 1000.0]),
        max_nfev=10000,
    )
    if not result.success:
        raise RuntimeError(result.message)
    gross_max, k, dark = result.x
    compensation = dark * k / (gross_max - dark) if gross_max > dark else np.nan
    fitted_1250 = response(1250.0, *result.x)
    # Comparable with the paper's "within 9% of maximum at 750" statement:
    # use the measured upper irradiance as the reference, not the asymptote.
    target = 0.9 * fitted_1250
    gross_target = target + dark
    q90_of_1250 = gross_target * k / (gross_max - gross_target)
    return {
        "gross_max": float(gross_max),
        "half_saturation_par": float(k),
        "dark_exchange_inferred": float(dark),
        "initial_gross_slope": float(gross_max / k),
        "compensation_par": float(compensation),
        "par_at_90pct_of_1250_net": float(q90_of_1250),
        "fitted_net_1250": float(fitted_1250),
        "rmse": float(np.sqrt(np.mean(result.fun**2))),
    }


def bootstrap(frame, draws=2000, seed=20261109):
    rng = np.random.default_rng(seed)
    blocks = sorted(frame["Block"].unique())
    samples = []
    for _ in range(draws):
        chosen = rng.choice(blocks, size=len(blocks), replace=True)
        sample = pd.concat([frame[frame["Block"] == block] for block in chosen])
        samples.append(fit_curve(sample))
    return pd.DataFrame(samples)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--outdir", type=Path, required=True)
    args = parser.parse_args()
    args.outdir.mkdir(parents=True, exist_ok=True)
    data = pd.read_csv(args.data)
    required = {"Block", "Shade", "Q", "CO2_flux"}
    if not required.issubset(data.columns):
        raise ValueError(f"Missing columns: {required - set(data.columns)}")

    summary = []
    grid = np.linspace(0, 1250, 501)
    fig, ax = plt.subplots(figsize=(8.3, 5.4))
    colors = {1: "#df6b26", 4: "#24745d"}
    for shade, label in [(1, "30% shade"), (4, "90% shade")]:
        frame = data.loc[data.Shade == shade]
        fit = fit_curve(frame)
        bs = bootstrap(frame)
        fit["shade"] = label
        for key in ("half_saturation_par", "initial_gross_slope", "compensation_par", "par_at_90pct_of_1250_net"):
            fit[key + "_ci95"] = [float(x) for x in bs[key].quantile([0.025, 0.975])]
        summary.append(fit)

        stats = frame.groupby("Q")["CO2_flux"].agg(["mean", "std", "count"])
        ax.errorbar(stats.index, stats["mean"],
                    yerr=stats["std"] / np.sqrt(stats["count"]),
                    fmt="o", capsize=3, color=colors[shade], label=label + " observations")
        ax.plot(grid, response(grid, fit["gross_max"], fit["half_saturation_par"],
                               fit["dark_exchange_inferred"]),
                color=colors[shade], linewidth=2, label=label + " fit")

    ax.axhline(0, color="0.4", linewidth=0.8)
    ax.set(xlim=(0, 1300), xlabel="PAR (µmol photons m⁻² s⁻¹)",
           ylabel="Net CO₂ exchange (reported CSV units)",
           title="SPRUCE Sphagnum light response, 2021")
    ax.legend(frameon=False, ncol=2, fontsize=8)
    ax.grid(alpha=0.15)
    fig.tight_layout()
    fig.savefig(args.outdir / "sphagnum_light_response_fit.png", dpi=180)
    plt.close(fig)

    with (args.outdir / "fit_summary.json").open("w") as handle:
        json.dump({"source": "https://doi.org/10.25581/spruce.106/1961626",
                   "model": "A_net(Q) = A_gross_max*Q/(Q+K) - R_inferred",
                   "caution": "Q=0 dark point absent; R and initial slope depend on fit form."
                              " Published CO2_flux units appear physiologically implausible;"
                              " compare curve shape, not absolute flux, pending unit audit.",
                   "fits": summary}, handle, indent=2)
    pd.DataFrame(summary).to_csv(args.outdir / "fit_summary.csv", index=False)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
