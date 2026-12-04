#!/usr/bin/env python3
"""Compare monthly US-MOz PHS-on/off ELM output with Shuttle observations."""

from __future__ import annotations

import argparse
import calendar
import csv
from collections import defaultdict
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from netCDF4 import Dataset, num2date


VARIABLES = ("NEE", "GPP", "ET", "FSH")
FLUX_VARS = ("NEE", "GPP", "EFLX_LH_TOT", "FSH")
LHV_J_KG = 2.45e6
SECONDS_PER_DAY = 86400.0


def month_key(date):
    return int(date.year), int(date.month)


def read_model_monthly(run_dir: Path, first_year: int, last_year: int):
    """Return monthly means from daily h1 history, weighted by time bounds."""
    records = defaultdict(lambda: defaultdict(list))
    files = sorted(run_dir.glob("*.elm.h1.*.nc"))
    if not files:
        raise FileNotFoundError(f"No ELM h1 files in {run_dir}")

    for path in files:
        with Dataset(path) as ds:
            if "time" not in ds.variables or "time_bounds" not in ds.variables:
                raise ValueError(f"Missing time metadata in {path}")
            tv = ds.variables["time"]
            bounds = np.asarray(ds.variables["time_bounds"][:])
            dates = num2date(bounds, tv.units,
                             calendar=getattr(tv, "calendar", "noleap"),
                             only_use_cftime_datetimes=True)
            arrays = {}
            for name in FLUX_VARS:
                if name not in ds.variables:
                    raise ValueError(f"{name} missing from {path}")
                var = ds.variables[name]
                values = np.ma.asarray(var[:])
                if values.ndim == 2:
                    values = values[:, 0]
                elif values.ndim != 1:
                    raise ValueError(f"Unexpected {name} dimensions {var.dimensions} in {path}")
                arrays[name] = np.ma.filled(values, np.nan).astype(float)

            for i, (start, end) in enumerate(dates):
                key = month_key(start)
                if key[0] < first_year or key[0] > last_year:
                    continue
                previous_month = ((int(end.year) - 1, 12) if int(end.month) == 1
                                  else (int(end.year), int(end.month) - 1))
                if month_key(end) != key and not (
                        int(end.day) == 1 and int(end.hour) == 0 and
                        int(end.minute) == 0 and key == previous_month):
                    raise ValueError(f"Unexpected interval spanning months in {path}: {start} to {end}")
                dt_seconds = float(bounds[i, 1] - bounds[i, 0]) * SECONDS_PER_DAY
                if dt_seconds <= 0:
                    raise ValueError(f"Nonpositive time interval in {path}")
                for name in FLUX_VARS:
                    value = arrays[name][i]
                    if np.isfinite(value):
                        records[key][name].append((value, dt_seconds))

    monthly = {}
    for key, values in records.items():
        if not all(values.get(name) for name in FLUX_VARS):
            continue
        seconds = sum(dt for _, dt in values["EFLX_LH_TOT"])
        days = seconds / SECONDS_PER_DAY
        carbon = {}
        for name in ("NEE", "GPP"):
            # Integrate g C m-2 s-1 over the month, then express as a daily mean.
            carbon[name] = sum(value * dt for value, dt in values[name]) / days
        le = sum(value * dt for value, dt in values["EFLX_LH_TOT"]) / seconds
        fsh = sum(value * dt for value, dt in values["FSH"]) / sum(
            dt for _, dt in values["FSH"])
        gregorian_days = calendar.monthrange(key[0], key[1])[1]
        monthly[key] = {
            "NEE": carbon["NEE"],
            "GPP": carbon["GPP"],
            "ET": le * gregorian_days * SECONDS_PER_DAY / LHV_J_KG,
            "FSH": fsh,
            "EFLX_LH_TOT": le,
            "model_days": days,
        }
    return monthly


def read_observations(path: Path, first_year: int, last_year: int):
    values = defaultdict(dict)
    units = {}
    with path.open(newline="") as handle:
        for row in csv.DictReader(handle):
            year = int(row["year"])
            month = int(row["month"])
            if not first_year <= year <= last_year:
                continue
            name = row["model_var"]
            if name not in ("NEE", "GPP", "EFLX_LH_TOT", "FSH"):
                continue
            raw = row["obs"].strip()
            if not raw or raw.lower() in ("nan", "na", "n/a", "nd"):
                continue
            values[(year, month)][name] = float(raw)
            units[name] = row["units"]
    out = {}
    for key, row in values.items():
        if "EFLX_LH_TOT" in row:
            day_count = calendar.monthrange(*key)[1]
            row["ET"] = row["EFLX_LH_TOT"] * day_count * SECONDS_PER_DAY / LHV_J_KG
        out[key] = row
    return out, units


def monthly_series(model, observations, keys):
    result = {}
    for variable in VARIABLES:
        for label, data in (("on", model["on"]), ("off", model["off"])):
            result[f"{variable}_{label}"] = np.array(
                [data.get(key, {}).get(variable, np.nan) for key in keys], dtype=float)
        obs_var = "EFLX_LH_TOT" if variable == "ET" else variable
        result[f"{variable}_obs"] = np.array(
            [observations.get(key, {}).get(variable,
                observations.get(key, {}).get(obs_var, np.nan)) for key in keys], dtype=float)
        result[f"{variable}_on_minus_off"] = (
            result[f"{variable}_on"] - result[f"{variable}_off"])
    return result


def write_csv(path: Path, keys, series):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["year", "month"] + list(series))
        for i, key in enumerate(keys):
            writer.writerow([key[0], key[1]] + [series[name][i] for name in series])


def score(model, obs, common):
    a = np.asarray([model[key] for key in common], dtype=float)
    b = np.asarray([obs[key] for key in common], dtype=float)
    valid = np.isfinite(a) & np.isfinite(b)
    a, b = a[valid], b[valid]
    if not len(a):
        return {"n": 0, "bias": np.nan, "rmse": np.nan, "correlation": np.nan,
                "model_mean": np.nan, "obs_mean": np.nan}
    return {
        "n": len(a),
        "bias": float(np.mean(a - b)),
        "rmse": float(np.sqrt(np.mean((a - b) ** 2))),
        "correlation": float(np.corrcoef(a, b)[0, 1]) if len(a) > 1 else np.nan,
        "model_mean": float(np.mean(a)),
        "obs_mean": float(np.mean(b)),
    }


def plot_results(path: Path, keys, series):
    labels = {
        "NEE": "NEE (g C m$^{-2}$ d$^{-1}$)",
        "GPP": "GPP (g C m$^{-2}$ d$^{-1}$)",
        "ET": "ET (mm month$^{-1}$)",
        "FSH": "FSH (W m$^{-2}$)",
    }
    x = np.array([year + (month - 0.5) / 12 for year, month in keys])
    fig, axes = plt.subplots(2, 2, figsize=(14, 8), sharex=True)
    for ax, var in zip(axes.flat, VARIABLES):
        ax.plot(x, series[f"{var}_off"], color="#3973ac", lw=1.5, label="PHS off")
        ax.plot(x, series[f"{var}_on"], color="#e47b20", lw=1.5, label="PHS on")
        ax.scatter(x, series[f"{var}_obs"], color="#222222", s=12,
                   label="AmeriFlux observation", zorder=3)
        ax.set_ylabel(labels[var])
        ax.grid(True, alpha=0.25)
        ax.set_xlim(2004, 2022)
    axes[1, 0].set_xlabel("Year")
    axes[1, 1].set_xlabel("Year")
    axes[0, 0].legend(frameon=False, ncol=3, fontsize=8)
    fig.suptitle("US-MOz monthly fluxes: PHS sensitivity and AmeriFlux observations")
    fig.text(0.5, 0.015,
             f"ET is converted from monthly mean latent heat using {LHV_J_KG:.2g} J kg$^{{-1}}$; "
             "model and observation use the same Gregorian month length.",
             ha="center", fontsize=9)
    fig.tight_layout(rect=(0, 0.04, 1, 0.96))
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=180)
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--on-run", type=Path, required=True)
    parser.add_argument("--off-run", type=Path, required=True)
    parser.add_argument("--observations", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--first-year", type=int, default=2004)
    parser.add_argument("--last-year", type=int, default=2021)
    args = parser.parse_args()

    on = read_model_monthly(args.on_run, args.first_year, args.last_year)
    off = read_model_monthly(args.off_run, args.first_year, args.last_year)
    obs, obs_units = read_observations(args.observations, args.first_year, args.last_year)
    keys = [(year, month) for year in range(args.first_year, args.last_year + 1)
            for month in range(1, 13)]
    series = monthly_series({"on": on, "off": off}, obs, keys)
    write_csv(args.output_dir / "monthly_timeseries.csv", keys, series)
    plot_results(args.output_dir / "monthly_flux_comparison.png", keys, series)

    metrics = []
    for variable in VARIABLES:
        obs_var = "ET" if variable == "ET" else variable
        obs_map = {key: row[obs_var] for key, row in obs.items() if obs_var in row}
        model_common = {label: {key: row[variable] for key, row in data.items()
                                if variable in row}
                        for label, data in (("PHS on", on), ("PHS off", off))}
        matched = sorted(set(obs_map) & set(model_common["PHS on"]) &
                         set(model_common["PHS off"]))
        for label in ("PHS on", "PHS off"):
            metrics.append({"variable": variable, "case": label,
                            "units": {"NEE": "g C m-2 d-1", "GPP": "g C m-2 d-1",
                                      "ET": "mm month-1", "FSH": "W m-2"}[variable],
                            **score(model_common[label], obs_map, matched)})
        delta = np.array([on[key][variable] - off[key][variable] for key in matched])
        metrics.append({"variable": variable, "case": "PHS on minus off",
                        "units": {"NEE": "g C m-2 d-1", "GPP": "g C m-2 d-1",
                                  "ET": "mm month-1", "FSH": "W m-2"}[variable],
                        "n": len(delta), "bias": float(np.mean(delta)) if len(delta) else np.nan,
                        "rmse": np.nan, "correlation": np.nan,
                        "model_mean": float(np.mean(delta)) if len(delta) else np.nan,
                        "obs_mean": np.nan})
    metrics_path = args.output_dir / "monthly_metrics.csv"
    metrics_path.parent.mkdir(parents=True, exist_ok=True)
    with metrics_path.open("w", newline="") as handle:
        fields = ["variable", "case", "units", "n", "bias", "rmse", "correlation",
                  "model_mean", "obs_mean"]
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(metrics)

    print(f"Wrote {args.output_dir / 'monthly_timeseries.csv'}")
    print(f"Wrote {metrics_path}")
    print(f"Wrote {args.output_dir / 'monthly_flux_comparison.png'}")
    print("Observation source units:", obs_units)
    common_all = [key for key, row in obs.items()
                  if all(name in row for name in ("NEE", "GPP", "ET", "FSH"))
                  and key in on and key in off]
    print("Common observed months:", len(common_all))


if __name__ == "__main__":
    main()
