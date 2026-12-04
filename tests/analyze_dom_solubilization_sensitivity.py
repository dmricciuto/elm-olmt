#!/usr/bin/env python3
"""Compare the 0.8-m depth-scalar SPRUCE run with anoxic DOM solubilization."""

from __future__ import annotations

import csv
import glob
from pathlib import Path

import matplotlib.pyplot as plt
import netCDF4
import numpy as np


SECYR = 365.0 * 86400.0
MC = 12.011
YEARS = range(55, 64)
GROWING = slice(120, 244)
OUT = Path("/code/elm-olmt/test_runs/20260925_dom_solubilization_anoxic_fraction05")
OBS = Path("/code/CLM_SPRUCE/scripts/UQ/constraints_ch4")
CASES = {
    "standard O response": (
        "/output/depthscalar08_solub00_9yr_mature/e3sm_run/"
        "20260925SOLUB00_US-SPR_ICB1850CNRDCTCBC_ad_spinup_microbe_domch4_9yr/run"
    ),
    "anoxic fraction = 0.5": (
        "/output/depthscalar08_solub05_9yr_mature_v2/e3sm_run/"
        "20260925SOLUB05V2_US-SPR_ICB1850CNRDCTCBC_ad_spinup_microbe_domch4_9yr/run"
    ),
}


def values(variable) -> np.ndarray:
    return np.ma.filled(variable[:], np.nan).astype(float)


def history(run: str, year: int) -> str:
    matches = glob.glob(f"{run}/*.elm.h3.{year:04d}-01-01-00000.nc")
    if len(matches) != 1:
        raise FileNotFoundError(f"Expected one h3 file for {run}, year {year}: {matches}")
    return matches[0]


def layer_thickness(depth: np.ndarray) -> np.ndarray:
    """Recover layer thicknesses from ELM layer-center depths."""
    interface = np.zeros(depth.size + 1)
    for level, center in enumerate(depth):
        interface[level + 1] = 2.0 * center - interface[level]
    return np.diff(interface)


def mapping(dataset: netCDF4.Dataset):
    active = values(dataset["cols1d_active"]) == 1
    natural = values(dataset["cols1d_itype_lunit"]) == 1
    topounit = values(dataset["cols1d_topounit"]).astype(int)
    columns = {
        topo: int(np.flatnonzero(active & natural & (topounit == topo))[0])
        for topo in (1, 2, 3)
    }
    grid_weight = values(dataset["cols1d_wtgcell"])
    weights = np.asarray([grid_weight[columns[2]], grid_weight[columns[3]]])
    weights /= weights.sum()
    return columns, weights


def pft_npp(dataset: netCDF4.Dataset, topo: int) -> float:
    active = values(dataset["pfts1d_active"]) == 1
    pft_topo = values(dataset["pfts1d_topounit"]).astype(int)
    weight = values(dataset["pfts1d_wtcol"])
    npp = values(dataset["NPP"])
    indices = np.flatnonzero(active & (pft_topo == topo))
    return float(sum(weight[index] * np.nanmean(npp[:, index]) for index in indices) * SECYR)


def observations(filename: str, carbon_mass: bool = False):
    depth, value = [], []
    with (OBS / filename).open() as stream:
        next(stream)
        for line in stream:
            fields = line.split()
            if len(fields) < 4 or int(fields[0]) != 2013:
                continue
            depth.append(float(fields[2]) / 100.0)
            value.append(float(fields[3]) * (MC if carbon_mass else 1.0))
    return np.asarray(depth), np.asarray(value)


def analyze(run: str):
    annual = []
    profile_chunks = {name: [] for name in ("doc", "acetate", "ch4", "o2")}
    depth = dz = weights = None
    volumetric_rates = (
        "MM_DOM_CASCADE_PROD",
        "MM_DOM_L1_PROD",
        "MM_DOM_OTHER_LITTER_PROD",
        "MM_DOM_SOM_PROD",
        "MM_DOM_FERMENTATION",
        "MM_DOM_STD_MICROBE_UPTAKE",
    )
    column_rates = ("MM_CH4_PROD", "MM_CH4_OXID")

    for year in YEARS:
        with netCDF4.Dataset(history(run, year)) as dataset:
            columns, weights = mapping(dataset)
            if depth is None:
                depth = values(dataset["levdcmp"])
                dz = layer_thickness(depth)
            row = {"year": year}
            for topo, label in ((2, "hollow"), (3, "hummock")):
                column = columns[topo]
                for name in volumetric_rates:
                    rate = values(dataset[name])[:, :, column]
                    row[f"{label}_{name}"] = float(
                        np.nansum(np.nanmean(rate, axis=0) * dz) * SECYR
                    )
                for name in column_rates:
                    row[f"{label}_{name}"] = float(
                        np.nanmean(values(dataset[name])[:, column]) * SECYR
                    )
                row[f"{label}_MM_SURFACE_CH4_FLUX"] = float(
                    np.nanmean(values(dataset["MM_SURFACE_CH4_FLUX"])[:, column])
                    * SECYR
                    * 1000.0
                )
                row[f"{label}_NPP"] = pft_npp(dataset, topo)

            for name in volumetric_rates + column_rates + ("MM_SURFACE_CH4_FLUX", "NPP"):
                row[f"bog_{name}"] = (
                    weights[0] * row[f"hollow_{name}"]
                    + weights[1] * row[f"hummock_{name}"]
                )
            annual.append(row)

            if year >= 61:
                theta = values(dataset["SOILLIQ"])[GROWING, :, :] / (1000.0 * dz[None, :, None])
                for column, column_weight in zip((columns[2], columns[3]), weights):
                    profile_chunks["doc"].append(
                        column_weight * values(dataset["MM_DOM_POREWATER_C"])[GROWING, :, column]
                    )
                    acetate_bulk = values(dataset["MM_ACETATE_C_SAT"])[GROWING, :, column]
                    profile_chunks["acetate"].append(
                        column_weight
                        * np.where(
                            theta[:, :, column] > 1.0e-12,
                            acetate_bulk / theta[:, :, column] / (2.0 * MC),
                            np.nan,
                        )
                    )
                    profile_chunks["ch4"].append(
                        column_weight * values(dataset["MM_CH4_POREWATER"])[GROWING, :, column]
                    )
                    profile_chunks["o2"].append(
                        column_weight * values(dataset["MM_O2_STRESS_UNSAT"])[GROWING, :, column]
                    )

    profiles = {}
    for name, chunks in profile_chunks.items():
        # Two weighted topounits per year; add each pair before averaging years/time.
        by_year = [chunks[index] + chunks[index + 1] for index in range(0, len(chunks), 2)]
        profiles[name] = np.nanmean(np.concatenate(by_year, axis=0), axis=0)
    return annual, profiles, depth, weights


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    results = {label: analyze(run) for label, run in CASES.items()}

    with (OUT / "annual_metrics.csv").open("w", newline="") as stream:
        rows = []
        for case, (annual, _profiles, _depth, _weights) in results.items():
            rows.extend({"case": case, **row} for row in annual)
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

    with (OUT / "late_growing_season_profiles.csv").open("w", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["case", "depth_m", "doc_gC_m3water", "acetate_mmol_L", "ch4_mmol_L", "o2_activity"])
        for case, (_annual, profiles, depth, _weights) in results.items():
            for level, z in enumerate(depth):
                writer.writerow([case, z, profiles["doc"][level], profiles["acetate"][level],
                                 profiles["ch4"][level], profiles["o2"][level]])

    colors = {"standard O response": "#4c78a8", "anoxic fraction = 0.5": "#d95f02"}
    fig, axes = plt.subplots(1, 3, figsize=(13.5, 5.7), sharey=True)
    for case, (_annual, profiles, depth, _weights) in results.items():
        axes[0].plot(profiles["doc"], depth, "o-", color=colors[case], label=case)
        axes[1].plot(profiles["acetate"], depth, "o-", color=colors[case])
        axes[2].plot(profiles["ch4"], depth, "o-", color=colors[case])
    for axis, (filename, carbon_mass) in zip(
        axes, (("CDOCS.txt", True), ("CACES.txt", False), ("CCON_CH4S.txt", False))
    ):
        obs_depth, obs_value = observations(filename, carbon_mass=carbon_mass)
        axis.scatter(obs_value, obs_depth, facecolors="none", edgecolors="0.25", alpha=0.55,
                     label="2013 observations" if axis is axes[0] else None)
    for axis, xlabel in zip(axes, ("DOC (g C m$^{-3}$ water)", "Acetate (mmol L$^{-1}$)",
                                   "CH$_4$ (mmol L$^{-1}$)")):
        axis.set_xlabel(xlabel)
        axis.set_ylim(2.5, 0.0)
        axis.grid(alpha=0.2)
    axes[0].set_ylabel("Depth below peat surface (m)")
    axes[0].legend(frameon=False)
    fig.suptitle("SPRUCE: effect of anoxic litter/SOM solubilization at 0.8 m depth e-folding")
    fig.text(0.5, 0.015, "Years 61–63, DOY 121–244; 34% hollow + 66% hummock; fen excluded.",
             ha="center", fontsize=9)
    fig.tight_layout(rect=(0, 0.04, 1, 0.95))
    fig.savefig(OUT / "late_profiles_comparison.png", dpi=210)
    plt.close(fig)

    fig, axes = plt.subplots(2, 2, figsize=(11.5, 7.5), sharex=True)
    for case, (annual, _profiles, _depth, _weights) in results.items():
        years = np.asarray([row["year"] for row in annual])
        total_solubilization = np.asarray([
            row["bog_MM_DOM_L1_PROD"] + row["bog_MM_DOM_OTHER_LITTER_PROD"]
            + row["bog_MM_DOM_SOM_PROD"] for row in annual
        ])
        axes[0, 0].plot(years, total_solubilization, "o-", color=colors[case], label=case)
        axes[0, 1].plot(years, [row["bog_MM_DOM_FERMENTATION"] for row in annual],
                        "o-", color=colors[case])
        axes[1, 0].plot(years, [row["bog_MM_CH4_PROD"] for row in annual],
                        "o-", color=colors[case], label=f"{case}: production")
        axes[1, 0].plot(years, [row["bog_MM_SURFACE_CH4_FLUX"] for row in annual],
                        "s--", color=colors[case], label=f"{case}: surface flux")
        axes[1, 1].plot(years, [row["bog_NPP"] for row in annual],
                        "o-", color=colors[case])
    axes[0, 0].set_ylabel("DOM solubilization\n(g C m$^{-2}$ yr$^{-1}$)")
    axes[0, 1].set_ylabel("DOM fermentation\n(g C m$^{-2}$ yr$^{-1}$)")
    axes[1, 0].set_ylabel("CH$_4$ C (g C m$^{-2}$ yr$^{-1}$)")
    axes[1, 1].set_ylabel("NPP (g C m$^{-2}$ yr$^{-1}$)")
    axes[1, 0].set_xlabel("Model year")
    axes[1, 1].set_xlabel("Model year")
    axes[0, 0].legend(frameon=False)
    axes[1, 0].legend(frameon=False, fontsize=8)
    for axis in axes.flat:
        axis.grid(alpha=0.2)
    fig.suptitle("SPRUCE 0.8 m depth-scalar solubilization sensitivity")
    fig.tight_layout(rect=(0, 0, 1, 0.95))
    fig.savefig(OUT / "annual_response_comparison.png", dpi=210)
    plt.close(fig)

    metric_names = (
        "MM_DOM_L1_PROD", "MM_DOM_OTHER_LITTER_PROD", "MM_DOM_SOM_PROD",
        "MM_DOM_FERMENTATION", "MM_CH4_PROD", "MM_CH4_OXID",
        "MM_SURFACE_CH4_FLUX", "NPP",
    )
    print("Bog weights (hollow, hummock):", results[next(iter(results))][3])
    for case, (annual, _profiles, _depth, _weights) in results.items():
        print("CASE", case)
        for name in metric_names:
            data = np.asarray([row[f"bog_{name}"] for row in annual])
            print(f"  {name:28s} {np.nanmean(data):12.6g}  last={data[-1]:12.6g}")
        for label in ("hollow", "hummock"):
            npp = np.mean([row[f"{label}_NPP"] for row in annual])
            prod = np.mean([row[f"{label}_MM_CH4_PROD"] for row in annual])
            print(f"  {label:8s} NPP={npp:.6g} CH4prod={prod:.6g}")

    baseline = results["standard O response"][0]
    treatment = results["anoxic fraction = 0.5"][0]
    print("PERCENT CHANGE (nine-year bog mean)")
    for name in metric_names:
        old = np.mean([row[f"bog_{name}"] for row in baseline])
        new = np.mean([row[f"bog_{name}"] for row in treatment])
        print(f"  {name:28s} {(new / old - 1.0) * 100.0:10.3f}%")


if __name__ == "__main__":
    main()
