"""Trace autumn 2021 water pathways in a paired SPRUCE hollow experiment."""

from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
from netCDF4 import Dataset
import numpy as np
import pandas as pd

from olmt_diagnostics.spruce import (
    _dates,
    _hollow_columns,
    read_water_table_observations,
)


FLUXES = (
    "RAIN", "SNOW", "QSNOMELT", "QTOPSOIL", "QINFL", "QOVER",
    "QDRAI", "QCHARGE", "QFLX_LAT_AQU", "QSOIL", "QVEGT", "QVEGE",
)
STOCKS = ("ZWT", "H2OSFC", "SNOWICE", "SNOWLIQ", "H2OSNO", "WA")
LAYERS = ("SOILICE", "SOILLIQ", "TSOI", "QFLX_SOIL_LIQ_UPPER", "QFLX_ROOTSOI")


def _weighted(dataset: Dataset, name: str, columns: np.ndarray, weights: np.ndarray) -> np.ndarray:
    variable = dataset.variables[name]
    data = np.ma.filled(variable[:], np.nan).astype(float)
    dims = variable.dimensions
    data = np.moveaxis(data, (dims.index("time"), dims.index("column")), (0, -1))
    return np.nansum(data[..., columns] * weights, axis=-1)


def read_trace(run_dir: Path, label: str) -> pd.DataFrame:
    matches = sorted(run_dir.glob("*.elm.h0.2021-01-01-00000.nc"))
    if len(matches) != 1:
        raise RuntimeError(f"Expected one daily 2021 history in {run_dir}, found {len(matches)}")
    with Dataset(matches[0]) as dataset:
        columns, weights = _hollow_columns(dataset)
        frame = pd.DataFrame({"date": _dates(dataset), "case": label})
        for name in FLUXES:
            frame[name + "_mm_day"] = 86400 * _weighted(dataset, name, columns, weights)
        for name in STOCKS:
            frame[name] = _weighted(dataset, name, columns, weights)
        for name in LAYERS:
            layer_values = _weighted(dataset, name, columns, weights)
            max_layers = 8 if name == "QFLX_SOIL_LIQ_UPPER" else 4
            for layer in range(max_layers):
                suffix = "_mm_day" if name.startswith("QFLX") else ""
                conversion = 86400 if suffix else 1
                frame[f"{name}_L{layer + 1}{suffix}"] = conversion * layer_values[:, layer]
    frame["wt_height_cm"] = 100 * (-frame["ZWT"] + frame["H2OSFC"] / 1000)
    return frame


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--control", required=True, type=Path)
    parser.add_argument("--pathway", required=True, type=Path)
    parser.add_argument("--observations", required=True, type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)

    obs = read_water_table_observations(args.observations, 2021, 2021)
    obs = obs[["date", "TAMB"]].rename(columns={"TAMB": "observed_wt_m"})
    frames = [read_trace(args.control, "control"), read_trace(args.pathway, "partial-ice path")]
    daily = pd.concat(frames, ignore_index=True).merge(obs, on="date", how="left")
    daily.to_csv(args.output_dir / "partial_ice_daily_trace_2021.csv", index=False)

    windows = {
        "early freeze, Nov 10-13": ("2021-11-10", "2021-11-13"),
        "partial ice, Nov 20-25": ("2021-11-20", "2021-11-25"),
        "rain on frozen peat, Dec 15-19": ("2021-12-15", "2021-12-19"),
        "all of Nov-Dec": ("2021-11-01", "2021-12-31"),
    }
    rows = []
    for name, (start, end) in windows.items():
        for label, group in daily.groupby("case"):
            subset = group[group["date"].between(start, end)].sort_values("date")
            prior = group[group["date"] < start].sort_values("date").iloc[-1]
            row = {"event": name, "case": label, "start": start, "end": end}
            for flux in FLUXES:
                row[flux + "_mm"] = subset[flux + "_mm_day"].sum()
            for layer in range(1, 9):
                row[f"upper_flux_L{layer}_mm"] = subset[
                    f"QFLX_SOIL_LIQ_UPPER_L{layer}_mm_day"
                ].sum()
            for stock in ("SNOWICE", "SNOWLIQ", "SOILICE_L1", "SOILLIQ_L1"):
                row[stock + "_change"] = subset[stock].iloc[-1] - prior[stock]
            row["wt_change_cm"] = subset["wt_height_cm"].iloc[-1] - prior["wt_height_cm"]
            rows.append(row)
    pd.DataFrame(rows).to_csv(args.output_dir / "partial_ice_event_budget_2021.csv", index=False)

    autumn = daily[daily["date"].between("2021-10-20", "2021-12-31")]
    fig, axes = plt.subplots(6, 1, figsize=(12, 14), sharex=True)
    colors = {"control": "#2166ac", "partial-ice path": "#b2182b"}
    base = autumn[autumn["case"] == "control"]
    axes[0].bar(base.date, base.RAIN_mm_day, color="tab:blue", label="Rain")
    axes[0].bar(base.date, base.SNOW_mm_day, bottom=base.RAIN_mm_day,
                color="0.65", label="Snow")
    axes[0].plot(base.date, base.QSNOMELT_mm_day, color="tab:orange", label="Snowmelt")
    axes[0].set_ylabel("Input (mm/day)")
    axes[0].legend(frameon=False, ncol=3)

    for label, group in autumn.groupby("case"):
        color = colors[label]
        axes[1].plot(group.date, group.SNOWICE + group.SNOWLIQ,
                     color=color, label=label)
        axes[2].plot(group.date, group.QINFL_mm_day, color=color, label=label)
        axes[2].plot(group.date, group.QFLX_SOIL_LIQ_UPPER_L2_mm_day,
                     color=color, linestyle="--", label=f"{label}: layer 1→2")
        axes[2].plot(group.date, group.QFLX_SOIL_LIQ_UPPER_L3_mm_day,
                     color=color, linestyle=":", label=f"{label}: layer 2→3")
        axes[2].plot(group.date, group.QFLX_SOIL_LIQ_UPPER_L5_mm_day,
                     color=color, linestyle="-.", label=f"{label}: layer 4→5")
        axes[3].plot(group.date, group.SOILICE_L1, color=color,
                     label=f"{label}: ice")
        axes[3].plot(group.date, group.SOILLIQ_L1, color=color, linestyle="--",
                     label=f"{label}: liquid")
        axes[4].plot(group.date, group.QCHARGE_mm_day, color=color,
                     label=f"{label}: QCHARGE")
        axes[4].plot(group.date, group.QDRAI_mm_day, color=color, linestyle="--",
                     label=f"{label}: drainage")
        axes[5].plot(group.date, group.wt_height_cm, color=color, label=label)
    axes[1].set_ylabel("Snow water (mm)")
    axes[2].set_ylabel("Downward flux (mm/day)")
    axes[3].set_ylabel("Layer-1 water (kg/m²)")
    axes[4].plot(base.date, base.QOVER_mm_day, color="0.4", linestyle=":",
                 label="Surface runoff (both)")
    axes[4].set_ylabel("Groundwater exchange,\nrunoff (mm/day)")
    axes[5].plot(base.date, 100 * base.observed_wt_m, color="black", label="Observed")
    axes[5].set_ylabel("Hollow WT height (cm)")
    axes[5].set_xlabel("2021 date")
    for ax in axes[1:]:
        ax.legend(frameon=False, fontsize=8, ncol=2, loc="best")
    for ax in axes:
        ax.grid(True, color="0.9", linewidth=0.6)
        ax.xaxis.set_major_locator(mdates.WeekdayLocator(byweekday=mdates.MO, interval=2))
        ax.xaxis.set_major_formatter(mdates.DateFormatter("%b %d"))
    fig.tight_layout()
    fig.savefig(args.output_dir / "partial_ice_trace_autumn_2021.png", dpi=180)
    plt.close(fig)


if __name__ == "__main__":
    main()
