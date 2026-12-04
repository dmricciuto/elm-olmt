#!/usr/bin/env python3
"""Compare SPRUCE final-spinup productivity and water tables between two runs."""

from __future__ import annotations

import argparse
import csv
import glob
import re
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.patches import Patch
import netCDF4
import numpy as np


SECONDS_PER_DAY = 86400.0
TOPOUNITS = {2: "Hollow", 3: "Hummock"}
PFTS = {
    3: "Evergreen tree",
    5: "Deciduous tree",
    14: "Shrub",
    18: "Moss",
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path, help="Baseline final-spinup run directory")
    parser.add_argument("experiment", type=Path, help="Experiment final-spinup run directory")
    parser.add_argument("output_dir", type=Path)
    parser.add_argument("--start-year", type=int, default=10)
    parser.add_argument("--end-year", type=int, default=18)
    return parser.parse_args()


def _year_from_path(path: str) -> int:
    match = re.search(r"\.h3\.(\d{4})-", path)
    if not match:
        raise ValueError(f"Cannot determine model year from {path}")
    return int(match.group(1))


def _as_float(variable) -> np.ndarray:
    return np.ma.filled(variable[:], np.nan).astype(float)


def _weighted_columns(dataset, variable: str, topounit: int) -> np.ndarray:
    active = np.asarray(dataset.variables["cols1d_active"][:]) != 0
    topo = np.asarray(dataset.variables["cols1d_topounit"][:])
    indices = np.where(active & (topo == topounit))[0]
    if indices.size == 0:
        raise RuntimeError(f"No active columns found for topounit {topounit}")
    weights = np.asarray(dataset.variables["cols1d_wttopounit"][:], dtype=float)[indices]
    values = _as_float(dataset.variables[variable])[:, ..., indices]
    weights = weights / np.sum(weights)
    if values.ndim == 2:
        return np.nansum(values * weights[None, :], axis=-1)
    return np.nansum(values * weights[None, None, :], axis=-1)


def _topounit_area_fractions(dataset) -> dict[int, float]:
    active = np.asarray(dataset.variables["cols1d_active"][:]) != 0
    topo = np.asarray(dataset.variables["cols1d_topounit"][:])
    weights = np.asarray(dataset.variables["cols1d_wtgcell"][:], dtype=float)
    result = {}
    for topounit in TOPOUNITS:
        indices = np.where(active & (topo == topounit))[0]
        result[topounit] = float(np.sum(weights[indices]))
    return result


def _annual_topounit_pft_npp(dataset, topounit: int, pft_type: int) -> float:
    active = np.asarray(dataset.variables["pfts1d_active"][:]) != 0
    topo = np.asarray(dataset.variables["pfts1d_topounit"][:])
    veg = np.asarray(dataset.variables["pfts1d_itype_veg"][:])
    indices = np.where(active & (topo == topounit) & (veg == pft_type))[0]
    if indices.size == 0:
        return 0.0
    weights = np.asarray(dataset.variables["pfts1d_wttopounit"][:], dtype=float)[indices]
    npp = _as_float(dataset.variables["NPP"])[:, indices]
    daily_topounit_contribution = np.nansum(npp * weights[None, :], axis=1)
    return float(np.nansum(daily_topounit_contribution) * SECONDS_PER_DAY)


def read_case(run_dir: Path, start_year: int, end_year: int) -> dict:
    files = [
        path for path in sorted(glob.glob(str(run_dir / "*.elm.h3.*.nc")))
        if start_year <= _year_from_path(path) <= end_year
    ]
    if len(files) != end_year - start_year + 1:
        raise RuntimeError(
            f"Expected {end_year - start_year + 1} annual h3 files in {run_dir}; "
            f"found {len(files)}"
        )

    xparts: list[np.ndarray] = []
    monthparts: list[np.ndarray] = []
    water_table = {topounit: [] for topounit in TOPOUNITS}
    frozen = {topounit: [] for topounit in TOPOUNITS}
    annual_pft = {pft: [] for pft in PFTS}
    annual_topounit = {topounit: [] for topounit in TOPOUNITS}
    annual_bog = []
    annual_enclosure = []
    area_fractions = None

    for path in files:
        year = _year_from_path(path)
        with netCDF4.Dataset(path) as dataset:
            time = dataset.variables["time"]
            dates = netCDF4.num2date(
                time[:], time.units, time.calendar, only_use_cftime_datetimes=True
            )
            doy = np.asarray([date.timetuple().tm_yday for date in dates], dtype=float)
            xparts.append(year + (doy - 1.0) / 365.0)
            monthparts.append(np.asarray([date.month for date in dates], dtype=int))

            if area_fractions is None:
                area_fractions = _topounit_area_fractions(dataset)
            bog_fraction = sum(area_fractions.values())

            topounit_pft = {}
            for topounit in TOPOUNITS:
                zwt = _weighted_columns(dataset, "ZWT", topounit)
                h2osfc = _weighted_columns(dataset, "H2OSFC", topounit)
                water_table[topounit].append(-zwt + h2osfc / 1000.0)
                soilice = _weighted_columns(dataset, "SOILICE", topounit)
                frozen[topounit].append(np.nansum(soilice, axis=1) > 0.01)

                topounit_pft[topounit] = {
                    pft: _annual_topounit_pft_npp(dataset, topounit, pft)
                    for pft in PFTS
                }
                annual_topounit[topounit].append(sum(topounit_pft[topounit].values()))

            for pft in PFTS:
                annual_pft[pft].append(
                    sum(
                        area_fractions[topounit] * topounit_pft[topounit][pft]
                        for topounit in TOPOUNITS
                    ) / bog_fraction
                )
            bog_npp = sum(
                area_fractions[topounit] * annual_topounit[topounit][-1]
                for topounit in TOPOUNITS
            ) / bog_fraction
            annual_bog.append(bog_npp)
            annual_enclosure.append(bog_npp * bog_fraction)

    return {
        "x": np.concatenate(xparts),
        "month": np.concatenate(monthparts),
        "water_table": {
            topounit: np.concatenate(values) for topounit, values in water_table.items()
        },
        "frozen": {topounit: np.concatenate(values) for topounit, values in frozen.items()},
        "annual_pft": {pft: np.asarray(values) for pft, values in annual_pft.items()},
        "annual_topounit": {
            topounit: np.asarray(values) for topounit, values in annual_topounit.items()
        },
        "annual_bog": np.asarray(annual_bog),
        "annual_enclosure": np.asarray(annual_enclosure),
        "area_fractions": area_fractions,
    }


def _shade_frozen(ax, x: np.ndarray, mask: np.ndarray) -> None:
    indices = np.where(mask)[0]
    if indices.size == 0:
        return
    starts = [indices[0]]
    ends = []
    for previous, current in zip(indices[:-1], indices[1:]):
        if current != previous + 1:
            ends.append(previous)
            starts.append(current)
    ends.append(indices[-1])
    half_day = 0.5 / 365.0
    for start, end in zip(starts, ends):
        ax.axvspan(x[start] - half_day, x[end] + half_day, color="0.88", zorder=0)


def _mean_std(values: np.ndarray) -> tuple[float, float]:
    return float(np.nanmean(values)), float(np.nanstd(values, ddof=1))


def make_plot(baseline: dict, experiment: dict, output_path: Path) -> None:
    colors = {"Baseline": "#4C78A8", "Corrected areas + rsnow=0.2": "#E45756"}
    cases = [("Baseline", baseline), ("Corrected areas + rsnow=0.2", experiment)]
    fig, axes = plt.subplots(2, 2, figsize=(14, 9), constrained_layout=True)

    for ax, topounit in zip(axes[0], TOPOUNITS):
        growing = (baseline["month"] >= 4) & (baseline["month"] <= 11)
        frozen_union = baseline["frozen"][topounit] | experiment["frozen"][topounit]
        _shade_frozen(ax, baseline["x"], growing & frozen_union)
        for label, case in cases:
            plotted = case["water_table"][topounit].copy()
            plotted[~growing] = np.nan
            ax.plot(
                case["x"], plotted,
                color=colors[label], linewidth=1.0, label=label,
            )
        ax.axhline(0.0, color="black", linewidth=0.8, alpha=0.7)
        ax.set_title(f"{TOPOUNITS[topounit]} water-table height")
        ax.set_ylabel("Height relative to local surface (m)")
        ax.set_xlabel("Final-spinup model year (April–November)")
        ax.set_xlim(10.20, 18.92)
        ax.grid(axis="y", alpha=0.25)
    axes[0, 0].legend(
        handles=[
            plt.Line2D([], [], color=colors[label], label=label) for label, _ in cases
        ] + [Patch(facecolor="0.88", label="Ice present in either run")],
        loc="lower left", fontsize=8,
    )

    ax = axes[1, 0]
    positions = np.arange(len(PFTS), dtype=float)
    width = 0.36
    for offset, (label, case) in zip((-width / 2, width / 2), cases):
        means, errors = zip(*[_mean_std(case["annual_pft"][pft]) for pft in PFTS])
        ax.bar(
            positions + offset, means, width, yerr=errors, capsize=3,
            color=colors[label], label=label,
        )
    ax.set_xticks(positions, list(PFTS.values()), rotation=18, ha="right")
    ax.set_ylabel("NPP contribution (g C m$^{-2}$ bog yr$^{-1}$)")
    ax.set_title("Open-bog-area NPP by PFT")
    ax.grid(axis="y", alpha=0.25)

    ax = axes[1, 1]
    ecosystem_labels = ["Hollow", "Hummock", "Bog mean", "Enclosure mean"]
    positions = np.arange(len(ecosystem_labels), dtype=float)
    for offset, (label, case) in zip((-width / 2, width / 2), cases):
        series = [
            case["annual_topounit"][2],
            case["annual_topounit"][3],
            case["annual_bog"],
            case["annual_enclosure"],
        ]
        means, errors = zip(*[_mean_std(values) for values in series])
        ax.bar(
            positions + offset, means, width, yerr=errors, capsize=3,
            color=colors[label], label=label,
        )
    ax.set_xticks(positions, ecosystem_labels, rotation=18, ha="right")
    ax.set_ylabel("NPP (g C m$^{-2}$ yr$^{-1}$)")
    ax.set_title("NPP by spatial basis")
    ax.grid(axis="y", alpha=0.25)
    ax.legend(loc="upper left", fontsize=8)

    old = baseline["area_fractions"]
    new = experiment["area_fractions"]
    fig.suptitle(
        "SPRUCE final-spinup comparison, years 10–18\n"
        f"Baseline hollow/hummock={old[2]:.3f}/{old[3]:.3f}; "
        f"corrected={new[2]:.3f}/{new[3]:.3f}, frustum snow retention=0.2",
        fontsize=14,
    )
    output_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output_path, dpi=180)
    fig.savefig(output_path.with_suffix(".pdf"))
    plt.close(fig)


def write_summary(baseline: dict, experiment: dict, path: Path) -> None:
    rows = []
    cases = [("baseline", baseline), ("corrected_rsnow02", experiment)]
    for case_name, case in cases:
        for topounit, label in TOPOUNITS.items():
            growing = (case["month"] >= 4) & (case["month"] <= 11)
            thawed = growing & ~case["frozen"][topounit]
            rows.append((case_name, f"{label.lower()}_thawed_growing_wt_height_m", *_mean_std(case["water_table"][topounit][thawed])))
            rows.append((case_name, f"{label.lower()}_npp_gC_m2_yr", *_mean_std(case["annual_topounit"][topounit])))
        rows.append((case_name, "bog_npp_gC_m2_yr", *_mean_std(case["annual_bog"])))
        rows.append((case_name, "enclosure_npp_gC_m2_yr", *_mean_std(case["annual_enclosure"])))
        for pft, label in PFTS.items():
            rows.append((case_name, f"bog_npp_{label.lower().replace(' ', '_')}_gC_m2_yr", *_mean_std(case["annual_pft"][pft])))

    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["case", "metric", "mean", "interannual_sd"])
        writer.writerows(rows)

    lookup = {(case, metric): mean for case, metric, mean, _ in rows}
    for metric in (
        "hollow_thawed_growing_wt_height_m",
        "hummock_thawed_growing_wt_height_m",
        "hollow_npp_gC_m2_yr",
        "hummock_npp_gC_m2_yr",
        "bog_npp_gC_m2_yr",
        "enclosure_npp_gC_m2_yr",
    ):
        old = lookup[("baseline", metric)]
        new = lookup[("corrected_rsnow02", metric)]
        percent = 100.0 * (new - old) / old if old != 0.0 else np.nan
        print(f"{metric}: {old:.4f} -> {new:.4f} ({new-old:+.4f}; {percent:+.2f}%)")


def main() -> None:
    args = parse_args()
    baseline = read_case(args.baseline, args.start_year, args.end_year)
    experiment = read_case(args.experiment, args.start_year, args.end_year)
    plot_path = args.output_dir / "spruce_rsnow02_productivity_zwt_comparison.png"
    make_plot(baseline, experiment, plot_path)
    write_summary(
        baseline, experiment,
        args.output_dir / "spruce_rsnow02_productivity_zwt_summary.csv",
    )
    print(f"Wrote {plot_path}")
    print(f"Wrote {plot_path.with_suffix('.pdf')}")


if __name__ == "__main__":
    main()
