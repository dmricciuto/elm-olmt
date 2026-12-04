#!/usr/bin/env python3
"""Compare a SPRUCE spinup hollow water table with ambient observations.

Accelerated-spinup model years do not have an observational calendar.  This
diagnostic therefore compares day-of-year climatologies, using the final model
years requested by the caller and all available ambient-reference data.  When
the forcing-year range is supplied it also pairs each repeated meteorological
year directly with observations from that calendar year.
"""

from __future__ import annotations

import argparse
import csv
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from netCDF4 import Dataset, num2date
import numpy as np


HOLLOW_TOPOUNIT = 2


def arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", type=Path, required=True)
    parser.add_argument("--obs-file", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--start-year", type=int, required=True)
    parser.add_argument("--end-year", type=int, required=True)
    parser.add_argument("--ice-threshold", type=float, default=0.1)
    parser.add_argument("--forcing-start-year", type=int)
    parser.add_argument("--forcing-end-year", type=int)
    return parser.parse_args()


def decode(value: object) -> str:
    if hasattr(value, "tobytes"):
        return value.tobytes().decode("utf-8", errors="ignore").strip("\x00 ")
    return str(value).strip()


def dates(dataset: Dataset) -> list[object]:
    time = dataset.variables["time"]
    return list(num2date(
        time[:], time.units, getattr(time, "calendar", "noleap"),
        only_use_cftime_datetimes=True,
    ))


def hollow_columns(dataset: Dataset) -> tuple[np.ndarray, np.ndarray]:
    topounit = np.asarray(dataset.variables["cols1d_topounit"][:], dtype=int)
    active = np.asarray(dataset.variables["cols1d_active"][:], dtype=int)
    grid_weight = np.asarray(dataset.variables["cols1d_wtgcell"][:], dtype=float)
    columns = np.where(
        (topounit == HOLLOW_TOPOUNIT) & (active == 1) & (grid_weight > 0)
    )[0]
    if not len(columns):
        raise RuntimeError("No active hollow columns found")
    if "cols1d_wttopounit" in dataset.variables:
        weights = np.asarray(dataset.variables["cols1d_wttopounit"][columns], dtype=float)
    else:
        weights = np.ones(len(columns), dtype=float)
    weights /= np.sum(weights)
    return columns, weights


def column_mean(dataset: Dataset, name: str, columns: np.ndarray, weights: np.ndarray) -> np.ndarray:
    values = np.ma.filled(dataset.variables[name][:, columns], np.nan).astype(float)
    if values.ndim == 1:
        values = values[:, np.newaxis]
    return np.nansum(values * weights[np.newaxis, :], axis=1)


def column_inventory(dataset: Dataset, name: str, columns: np.ndarray, weights: np.ndarray) -> np.ndarray:
    variable = dataset.variables[name]
    values = np.ma.filled(variable[:], np.nan).astype(float)
    values = np.moveaxis(
        values,
        (variable.dimensions.index("time"), variable.dimensions.index("column")),
        (0, 1),
    )[:, columns, ...]
    if values.ndim > 2:
        values = np.nansum(values, axis=tuple(range(2, values.ndim)))
    return np.nansum(values * weights[np.newaxis, :], axis=1)


def history_files(run_dir: Path, start_year: int, end_year: int) -> list[Path]:
    selected: list[Path] = []
    for year in range(start_year, end_year + 1):
        candidates = sorted(run_dir.glob(f"*.elm.h*.{year:04d}-*.nc"))
        matches = []
        for path in candidates:
            with Dataset(path) as dataset:
                if all(name in dataset.variables for name in ("ZWT", "H2OSFC", "SOILICE")):
                    if "column" in dataset.variables["ZWT"].dimensions and len(dataset.dimensions["time"]) > 300:
                        matches.append(path)
        if len(matches) != 1:
            raise RuntimeError(f"Expected one daily column file for year {year}; found {matches}")
        selected.append(matches[0])
    return selected


def read_model(run_dir: Path, start_year: int, end_year: int, ice_threshold: float) -> dict[str, np.ndarray]:
    result = {"year": [], "doy": [], "wt": [], "ice": [], "qdrai": []}
    for path in history_files(run_dir, start_year, end_year):
        with Dataset(path) as dataset:
            model_dates = dates(dataset)
            columns, weights = hollow_columns(dataset)
            zwt = column_mean(dataset, "ZWT", columns, weights)
            h2osfc = column_mean(dataset, "H2OSFC", columns, weights)
            soilice = column_inventory(dataset, "SOILICE", columns, weights)
            qdrai = column_mean(dataset, "QDRAI", columns, weights)
            result["year"].extend(value.year for value in model_dates)
            result["doy"].extend(value.dayofyr for value in model_dates)
            result["wt"].extend(-zwt + h2osfc / 1000.0)
            result["ice"].extend(soilice > ice_threshold)
            result["qdrai"].extend(qdrai)
    return {name: np.asarray(value) for name, value in result.items()}


def read_observations(path: Path) -> dict[str, np.ndarray]:
    with Dataset(path) as dataset:
        obs_dates = dates(dataset)
        groups = [decode(value) for value in dataset.variables["plot_group"][:]]
        indices = np.asarray([i for i, group in enumerate(groups) if group == "ambient_reference"])
        if not len(indices):
            raise RuntimeError("No ambient_reference observation group found")
        height = np.ma.filled(
            dataset.variables["wt_height_above_hollow_m"][:, indices], np.nan
        ).astype(float)
        count = np.sum(np.isfinite(height), axis=1)
        mean = np.divide(
            np.nansum(height, axis=1), count,
            out=np.full(height.shape[0], np.nan), where=count > 0,
        )
    return {
        "year": np.asarray([value.year for value in obs_dates]),
        "doy": np.asarray([value.dayofyr for value in obs_dates]),
        "wt": mean,
    }


def climatology(doy: np.ndarray, values: np.ndarray, mask: np.ndarray | None = None) -> dict[str, np.ndarray]:
    if mask is None:
        mask = np.ones(len(values), dtype=bool)
    days = np.arange(1, 366)
    mean = np.full(365, np.nan)
    p10 = np.full(365, np.nan)
    p90 = np.full(365, np.nan)
    for index, day in enumerate(days):
        selected = values[(doy == day) & mask & np.isfinite(values)]
        if len(selected):
            mean[index] = np.mean(selected)
            p10[index] = np.percentile(selected, 10)
            p90[index] = np.percentile(selected, 90)
    return {"doy": days, "mean": mean, "p10": p10, "p90": p90}


def metrics(model: dict[str, np.ndarray], observed: dict[str, np.ndarray]) -> dict[str, float]:
    model_clim = climatology(model["doy"], model["wt"], ~model["ice"])
    obs_clim = climatology(observed["doy"], observed["wt"])
    growing = (model_clim["doy"] >= 91) & (model_clim["doy"] <= 334)
    valid = growing & np.isfinite(model_clim["mean"]) & np.isfinite(obs_clim["mean"])
    difference = model_clim["mean"][valid] - obs_clim["mean"][valid]
    correlation = np.corrcoef(model_clim["mean"][valid], obs_clim["mean"][valid])[0, 1]
    return {
        "n_day_of_year": int(np.sum(valid)),
        "model_mean_m": float(np.mean(model_clim["mean"][valid])),
        "observed_mean_m": float(np.mean(obs_clim["mean"][valid])),
        "bias_m": float(np.mean(difference)),
        "rmse_m": float(np.sqrt(np.mean(difference**2))),
        "r_squared": float(correlation**2),
        "model_frozen_fraction": float(np.mean(model["ice"])),
        "hollow_qdrai_mm_yr": float(np.mean(model["qdrai"]) * 365.0 * 86400.0),
    }


def forcing_alignment(
    model: dict[str, np.ndarray], observed: dict[str, np.ndarray],
    forcing_start_year: int, forcing_end_year: int,
) -> tuple[dict[str, np.ndarray], dict[str, float]]:
    cycle = forcing_end_year - forcing_start_year + 1
    if cycle <= 0:
        raise ValueError("forcing-end-year must be at least forcing-start-year")
    # Match the CPL-bypass spinup phasing in lnd_import_export.F90.  ELM
    # shifts a repeated meteorological cycle so the same phase would continue
    # through model year 1850.  For the 2015--2023 SPRUCE forcing this means
    # model year 1 (and therefore year 10) uses 2021, not 2015.
    aligned_cycle_start = forcing_start_year
    while aligned_cycle_start > 1850:
        aligned_cycle_start -= cycle
    phase = (1850 - aligned_cycle_start) % cycle
    forcing_year = forcing_start_year + ((model["year"] - 1 + phase) % cycle)
    observed_lookup = {
        (int(year), int(day)): float(value)
        for year, day, value in zip(observed["year"], observed["doy"], observed["wt"])
        if np.isfinite(value)
    }
    matched_observed = np.asarray([
        observed_lookup.get((int(year), int(day)), np.nan)
        for year, day in zip(forcing_year, model["doy"])
    ])
    growing = (model["doy"] >= 91) & (model["doy"] <= 334)
    valid = growing & ~model["ice"] & np.isfinite(model["wt"]) & np.isfinite(matched_observed)
    difference = model["wt"][valid] - matched_observed[valid]
    correlation = np.corrcoef(model["wt"][valid], matched_observed[valid])[0, 1]
    aligned = {
        **model,
        "forcing_year": forcing_year,
        "observed_wt": matched_observed,
        "valid": valid,
    }
    summary = {
        "n_daily_pairs": int(np.count_nonzero(valid)),
        "model_mean_m": float(np.mean(model["wt"][valid])),
        "observed_mean_m": float(np.mean(matched_observed[valid])),
        "bias_m": float(np.mean(difference)),
        "rmse_m": float(np.sqrt(np.mean(difference**2))),
        "r_squared": float(correlation**2),
    }
    return aligned, summary


def make_forcing_aligned_plot(
    aligned: dict[str, np.ndarray], summary: dict[str, float], output: Path,
    forcing_start_year: int, forcing_end_year: int,
) -> None:
    forcing_years = np.arange(forcing_start_year, forcing_end_year + 1)
    ncols = 3
    nrows = int(np.ceil(len(forcing_years) / ncols))
    figure, axes = plt.subplots(
        nrows, ncols, figsize=(13.2, 3.25 * nrows), sharex=True, sharey=True,
        constrained_layout=True,
    )
    axes = np.atleast_1d(axes).ravel()
    for axis, year in zip(axes, forcing_years):
        selected = aligned["forcing_year"] == year
        axis.plot(
            aligned["doy"][selected], 100.0 * aligned["observed_wt"][selected],
            color="black", linewidth=1.2, label="Observed ambient",
        )
        axis.plot(
            aligned["doy"][selected], 100.0 * aligned["wt"][selected],
            color="#2166ac", linewidth=1.3, label="ELM",
        )
        frozen_days = aligned["doy"][selected & aligned["ice"]]
        for day in frozen_days:
            axis.axvspan(day - 0.5, day + 0.5, color="0.88", linewidth=0, zorder=0)
        valid = selected & aligned["valid"]
        if np.any(valid):
            difference = aligned["wt"][valid] - aligned["observed_wt"][valid]
            axis.text(
                0.03, 0.04,
                f"bias {100*np.mean(difference):+.1f} cm\n"
                f"RMSE {100*np.sqrt(np.mean(difference**2)):.1f} cm",
                transform=axis.transAxes, va="bottom", fontsize=8,
                bbox={"facecolor": "white", "alpha": 0.75, "edgecolor": "none"},
            )
        axis.set_title(str(year), loc="left")
        axis.set_xlim(91, 334)
        axis.axhline(0, color="0.55", linewidth=0.7)
        axis.grid(alpha=0.18)
    for axis in axes[len(forcing_years):]:
        axis.set_visible(False)
    for axis in axes[-ncols:]:
        axis.set_xlabel("Day of year")
    for axis in axes[::ncols]:
        axis.set_ylabel("Hollow WT height (cm)")
    axes[0].legend(frameon=False, loc="upper right")
    figure.suptitle(
        "SPRUCE hollow water table: repeated forcing years aligned to ambient observations\n"
        f"thawed April–November: R²={summary['r_squared']:.2f}, "
        f"RMSE={100*summary['rmse_m']:.1f} cm, bias={100*summary['bias_m']:+.1f} cm; "
        "gray = modeled soil ice",
        fontsize=13,
    )
    figure.savefig(output, dpi=210)
    plt.close(figure)


def make_plot(model: dict[str, np.ndarray], observed: dict[str, np.ndarray], output: Path) -> None:
    model_clim = climatology(model["doy"], model["wt"])
    obs_clim = climatology(observed["doy"], observed["wt"])
    summary = metrics(model, observed)
    days = np.arange(1, 366)
    ice_fraction = np.asarray([
        np.mean(model["ice"][model["doy"] == day]) if np.any(model["doy"] == day) else np.nan
        for day in days
    ])

    figure, axes = plt.subplots(2, 1, figsize=(12.5, 8.5), constrained_layout=True)
    axis = axes[0]
    for year in np.unique(model["year"]):
        selected = model["year"] == year
        axis.plot(model["doy"][selected], 100.0 * model["wt"][selected],
                  color="#2166ac", alpha=0.24, linewidth=0.7)
    for year in np.unique(observed["year"]):
        selected = observed["year"] == year
        axis.plot(observed["doy"][selected], 100.0 * observed["wt"][selected],
                  color="0.35", alpha=0.20, linewidth=0.65)
    axis.plot([], [], color="#2166ac", label="ELM individual model years")
    axis.plot([], [], color="0.35", label="Observed individual years")
    axis.set(title="Individual years", ylabel="Hollow water-table height (cm)", xlim=(91, 334))
    axis.axhline(0, color="0.55", linewidth=0.7)
    axis.grid(alpha=0.18)
    axis.legend(frameon=False, loc="lower left")

    axis = axes[1]
    majority_ice = ice_fraction > 0.5
    padded = np.r_[False, majority_ice, False]
    transitions = np.flatnonzero(padded[1:] != padded[:-1])
    for start, stop in transitions.reshape(-1, 2):
        axis.axvspan(days[start], days[stop - 1], color="0.88", linewidth=0, zorder=0)
    axis.fill_between(obs_clim["doy"], 100.0 * obs_clim["p10"], 100.0 * obs_clim["p90"],
                      color="0.75", alpha=0.45, linewidth=0, label="Observed 10–90%")
    axis.fill_between(model_clim["doy"], 100.0 * model_clim["p10"], 100.0 * model_clim["p90"],
                      color="#92c5de", alpha=0.45, linewidth=0, label="ELM 10–90%")
    axis.plot(obs_clim["doy"], 100.0 * obs_clim["mean"], color="black", linewidth=1.5,
              label="Observed mean")
    axis.plot(model_clim["doy"], 100.0 * model_clim["mean"], color="#2166ac", linewidth=1.5,
              label="ELM mean")
    text = (
        f"April–November seasonal climatology\n"
        f"R²={summary['r_squared']:.2f}   RMSE={100*summary['rmse_m']:.1f} cm\n"
        f"Mean ELM/obs={100*summary['model_mean_m']:.1f}/{100*summary['observed_mean_m']:.1f} cm\n"
        f"Bias={100*summary['bias_m']:+.1f} cm"
    )
    axis.text(0.015, 0.035, text, transform=axis.transAxes, ha="left", va="bottom", fontsize=9,
              bbox={"facecolor": "white", "alpha": 0.82, "edgecolor": "0.75"})
    axis.set(title="Day-of-year climatology", xlabel="Day of year",
             ylabel="Hollow water-table height (cm)", xlim=(91, 334))
    axis.axhline(0, color="0.55", linewidth=0.7)
    axis.grid(alpha=0.18)
    axis.legend(frameon=False, loc="lower right", ncol=2)
    figure.suptitle(
        "SPRUCE spinup versus ambient-reference observations\n"
        "ELM water-table height = -ZWT + H2OSFC/1000; gray = ice in most model years; metrics use thawed days"
    )
    figure.savefig(output, dpi=210)
    plt.close(figure)


def main() -> None:
    args = arguments()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    model = read_model(args.run_dir, args.start_year, args.end_year, args.ice_threshold)
    observed = read_observations(args.obs_file)
    summary = metrics(model, observed)
    make_plot(model, observed, args.output_dir / "hollow_water_table_vs_obs_climatology.png")
    with (args.output_dir / "hollow_water_table_vs_obs_metrics.csv").open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(summary))
        writer.writeheader()
        writer.writerow(summary)
    if (args.forcing_start_year is None) != (args.forcing_end_year is None):
        raise ValueError("Supply both --forcing-start-year and --forcing-end-year")
    if args.forcing_start_year is not None:
        aligned, aligned_summary = forcing_alignment(
            model, observed, args.forcing_start_year, args.forcing_end_year
        )
        make_forcing_aligned_plot(
            aligned, aligned_summary,
            args.output_dir / "hollow_water_table_vs_obs_forcing_aligned.png",
            args.forcing_start_year, args.forcing_end_year,
        )
        with (args.output_dir / "hollow_water_table_vs_obs_forcing_aligned_metrics.csv").open(
            "w", newline=""
        ) as handle:
            writer = csv.DictWriter(handle, fieldnames=list(aligned_summary))
            writer.writeheader()
            writer.writerow(aligned_summary)
        for key, value in aligned_summary.items():
            print(f"forcing_aligned_{key}: {value}")
    for key, value in summary.items():
        print(f"{key}: {value}")


if __name__ == "__main__":
    main()
