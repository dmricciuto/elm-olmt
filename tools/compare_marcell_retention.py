"""Offline Marcell peat retention comparison; does not alter ELM parameters.

Usage: python tools/compare_marcell_retention.py --member-dir tmp/member245_hydrology_20261029
The Boelter observations are transcribed in data/spruce/boelter1964.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import netCDF4
import numpy as np
import pandas as pd
from scipy.optimize import least_squares


ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data/spruce/boelter1964/retention_low_suction.csv"
BAR_TO_MM = 1e5 / (1000.0 * 9.80665) * 1000.0
PARTICLE_DENSITY = 1260.0  # JULES/ELM default, kg dry matter m-3
ZSAPRIC_M = 0.40  # pftvarcon fallback when peat_zsapric_depth is absent


def theta(phi, b, suction_mm, head_mm):
    """The shifted Clapp-Hornberger equilibrium curve in SoilWaterMovementMod."""
    return phi * (1.0 + np.maximum(head_mm, 0.0) / suction_mm) ** (-1.0 / b)


def jules(depth_m, density, head_mm, scales):
    del depth_m
    phi = 1.0 - density / PARTICLE_DENSITY
    b = scales[1] * (0.0304 * density + 1.53)
    suction = scales[0] * 1000.0 * np.exp(0.023 * density - 5.08)
    return theta(phi, b, suction, head_mm)


def original_elm(depth_m, density, head_mm, fit=None):
    """Hollow bog organic branch; assumes organic fraction 1 and zsapric=0.4 m.

    The optional fit keeps the original depth-linear-to-sapric structure, but
    refits its surface/deep b and suction endpoints offline. These four
    endpoints are not currently four independently exposed ELM parameters.
    """
    del density
    f = np.clip(np.asarray(depth_m) / ZSAPRIC_M, 0.0, 1.0)
    phi = 0.93 - 0.1 * f
    if fit is None:
        b = 2.7 + 9.3 * f
        suction = 10.3 - 0.2 * f
    else:
        b = fit[0] + (fit[1] - fit[0]) * f
        suction = fit[2] + (fit[3] - fit[2]) * f
    return theta(phi, b, suction, head_mm)


def scores(observed, predicted):
    residual = predicted - observed
    return np.sqrt(np.mean(residual**2)), np.mean(residual)


def read_member(member_dir):
    param_path = next(member_dir.glob("clm_params_*.nc"))
    with netCDF4.Dataset(param_path) as ds:
        def parameter(name):
            return float(np.asarray(ds.variables[name][:]).ravel()[0])
        scales = np.array([parameter("peat_jules_sucsat_scale"),
                           parameter("peat_jules_b_scale")])
        density_surface = parameter("peat_compaction_surface_density")
        density_deep = parameter("peat_compaction_deep_density")
        carbon_fraction = parameter("peat_hydraulic_carbon_fraction")
        width = parameter("peat_compaction_transition_width")
    with netCDF4.Dataset(member_dir / "surfdata.nc") as ds:
        acrotelm = float(ds.variables["TopounitAcrotelmDepth"][1, 0])
    with netCDF4.Dataset(next(member_dir.glob("*elm.h0.2021-*.nc"))) as ds:
        centers = np.asarray(ds.variables["levgrnd"][:10], dtype=float)
    interfaces = np.r_[0.0, 0.5 * (centers[:-1] + centers[1:]),
                       centers[-1] + 0.5 * (centers[-1] - centers[-2])]
    dz = np.r_[0.5 * (centers[0] + centers[1]),
               0.5 * (centers[2:] - centers[:-2]),
               centers[-1] - centers[-2]]
    tops = np.maximum(0.0, centers - 0.5 * dz)
    bottoms = tops + dz

    def integral(z):
        return np.where(z <= acrotelm, 0.0,
                        np.where(z < acrotelm + width,
                                 (z - acrotelm)**2 / (2 * width),
                                 z - acrotelm - width / 2))

    fraction = np.clip((integral(bottoms) - integral(tops)) / dz, 0, 1)
    density = (density_surface +
               (density_deep - density_surface) * fraction) / carbon_fraction
    return scales, {"centers": centers, "interfaces": interfaces,
                    "density": density, "acrotelm": acrotelm}


def full_profile_sy(wt_m, model, depth_grid_m):
    """Derivative of equilibrium whole-column storage with respect to WT.

    This is an illustrative equilibrium storage derivative, not ELM's local
    Sy code and not an observed Marcell Sy estimate.
    """
    delta = 0.0005
    dz = depth_grid_m[1] - depth_grid_m[0]

    def storage(wt):
        h = np.maximum(wt - depth_grid_m, 0.0) * 1000.0
        return np.sum(model(depth_grid_m, h)) * dz

    return -(storage(wt_m + delta) - storage(wt_m - delta)) / (2 * delta)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--member-dir", type=Path, required=True)
    parser.add_argument("--exclude-live-moss", action="store_true",
                        help="Fit only the five peat horizons below live moss")
    parser.add_argument("--output-dir", type=Path,
                        default=ROOT / "tmp/marcell_retention_20261029")
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    observed = pd.read_csv(DATA)
    if args.exclude_live_moss:
        observed = observed.loc[observed.peat_type != "live_moss"].copy()
    unsat = observed[observed.suction_bar > 0].copy()
    z = unsat.depth_mid_cm.to_numpy() / 100.0
    rho = unsat.bulk_density_kg_m3.to_numpy()
    h = unsat.suction_bar.to_numpy() * BAR_TO_MM
    y = unsat.water_content_m3_m3.to_numpy()
    member_scales, member_profile = read_member(args.member_dir)

    fit_j = least_squares(
        lambda x: jules(z, rho, h, np.exp(x)) - y,
        np.log([1, 1]), bounds=(np.log([0.01, 0.1]), np.log([100, 100])))
    j_scales = np.exp(fit_j.x)
    fit_e = least_squares(
        lambda x: original_elm(z, rho, h, np.exp(x)) - y,
        np.log([2.7, 12, 10.3, 10.1]),
        bounds=(np.log([1.0, 1.0, 1.0, 1.0]),
                np.log([50, 50, 5000, 5000])))
    e_params = np.exp(fit_e.x)
    predictions = {
        "JULES member 245": jules(z, rho, h, member_scales),
        "JULES refit": jules(z, rho, h, j_scales),
        "ELM organic original": original_elm(z, rho, h),
        "ELM depth refit": original_elm(z, rho, h, e_params),
    }
    rows = []
    for name, values in predictions.items():
        rmse, bias = scores(y, values)
        rows.append({"formulation": name, "rmse_m3_m3": rmse,
                     "bias_m3_m3": bias})
    pd.DataFrame(rows).to_csv(args.output_dir / "fit_scores.csv", index=False)
    pd.DataFrame([
        {"formulation": "JULES member 245", "suction_scale": member_scales[0],
         "b_scale": member_scales[1]},
        {"formulation": "JULES refit", "suction_scale": j_scales[0],
         "b_scale": j_scales[1]},
        {"formulation": "ELM organic original", "b_surface": 2.7,
         "b_40cm": 12.0, "suction_surface_mm": 10.3,
         "suction_40cm_mm": 10.1},
        {"formulation": "ELM depth refit", "b_surface": e_params[0],
         "b_40cm": e_params[1], "suction_surface_mm": e_params[2],
         "suction_40cm_mm": e_params[3]},
    ]).to_csv(args.output_dir / "fit_parameters.csv", index=False)

    plt.rcParams.update({"font.size": 10, "axes.grid": True, "grid.alpha": 0.2})
    fig, axes = plt.subplots(2, 3, figsize=(14, 8.6), sharex=True, sharey=True)
    colors = {"JULES member 245": "#267883", "JULES refit": "#db8540",
              "ELM organic original": "#8056a8", "ELM depth refit": "#c34b6b"}
    for ax, (peat_type, group) in zip(axes.ravel(), observed.groupby("peat_type", sort=False)):
        depth = float(group.depth_mid_cm.iloc[0])
        density = float(group.bulk_density_kg_m3.iloc[0])
        head_cm = np.linspace(0, 105, 300)
        head_mm = head_cm * 10
        dep = np.full_like(head_mm, depth / 100)
        den = np.full_like(head_mm, density)
        curves = {
            "JULES member 245": jules(dep, den, head_mm, member_scales),
            "JULES refit": jules(dep, den, head_mm, j_scales),
            "ELM organic original": original_elm(dep, den, head_mm),
            "ELM depth refit": original_elm(dep, den, head_mm, e_params),
        }
        for name, values in curves.items():
            ax.plot(head_cm, values, label=name, color=colors[name], lw=1.6)
        ax.scatter(group.suction_bar * BAR_TO_MM / 10,
                   group.water_content_m3_m3, color="black", s=18, zorder=5,
                   label="Boelter 1964")
        ax.set_title(f"{peat_type.replace('_', ' ')}; {depth:.0f} cm, {density:.0f} kg m$^{{-3}}$")
        ax.set_xlim(0, 105)
        ax.set_ylim(0, 1.05)
    for ax in axes.ravel()[observed.peat_type.nunique():]:
        ax.set_visible(False)
    for ax in axes[-1]:
        ax.set_xlabel("Suction head (cm water)")
    for ax in axes[:, 0]:
        ax.set_ylabel("Volumetric water content")
    handles, labels = axes[0, 0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="upper center", bbox_to_anchor=(0.5, 1.015),
               ncol=5, frameon=False)
    fit_label = "excluding live moss" if args.exclude_live_moss else "all horizons"
    fig.suptitle(f"Marcell peat retention ({fit_label}): observed vs ELM/JULES", y=1.07,
                 fontsize=14)
    fig.tight_layout()
    fig.savefig(args.output_dir / "marcell_retention_curves.png", dpi=170,
                bbox_inches="tight")
    plt.close(fig)

    # Compare the retention alternatives on member 245's *same* prescribed
    # density profile. This holds density fixed and changes only retention.
    depth_grid = np.arange(0.0005, 1.0005, 0.001)
    layer = np.clip(np.searchsorted(member_profile["interfaces"], depth_grid,
                                    side="right") - 1,
                    0, len(member_profile["density"]) - 1)
    sample_density = member_profile["density"][layer]
    wt = np.linspace(0.01, 0.60, 100)
    models = {
        "JULES member 245": lambda d, h: jules(d, sample_density, h, member_scales),
        "JULES refit": lambda d, h: jules(d, sample_density, h, j_scales),
        "ELM organic original": lambda d, h: original_elm(d, sample_density, h),
        "ELM depth refit": lambda d, h: original_elm(d, sample_density, h, e_params),
    }
    fig, ax = plt.subplots(figsize=(9, 5.2))
    for name, model in models.items():
        sy = [full_profile_sy(w, model, depth_grid) for w in wt]
        ax.plot(wt * 100, sy, label=name, color=colors[name], lw=2)
    ax.axvline(30, color="0.5", ls="--", lw=1, label="Member 245 hollow acrotelm")
    ax.set(xlabel="Water-table depth below surface (cm)",
           ylabel="Whole-column equilibrium $S_y$ (fraction)",
           title="Illustrative storage derivative; member 245 density held fixed")
    ax.set_ylim(bottom=0)
    ax.legend(frameon=False, fontsize=8)
    fig.tight_layout()
    fig.savefig(args.output_dir / "marcell_implied_specific_yield.png", dpi=170)
    plt.close(fig)

    print(pd.DataFrame(rows).to_string(index=False))
    print("member JULES scales (sucsat,b):", member_scales)
    print("refit JULES scales (sucsat,b):", j_scales)
    print("refit ELM depth endpoints (b0,b40cm,suction0,suction40cm mm):", e_params)
    print("outputs:", args.output_dir)


if __name__ == "__main__":
    main()
