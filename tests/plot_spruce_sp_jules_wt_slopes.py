"""Plot SPRUCE hollow drawdown and rewetting for paired JULES hydraulics runs."""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import xarray as xr


ROOT = Path("test_runs/SPRSP_JULES9_20261027")
REFERENCE = Path(
    "test_runs/SPRSP_SYHALF_20261026/member1/"
    "rain_wt_daily_weather_aligned_2021.csv"
)
RUNROOT = Path("/output/e3sm_run")
PREFIXES = {
    "JULES peat on": "SPRSPJON9_20261027",
    "JULES peat off": "SPRSPJOFF9_20261027",
}


def water_table(prefix: str) -> np.ndarray:
    case = f"{prefix}_US-SPR_ICBELMBC"
    path = RUNROOT / case / "run" / f"{case}.elm.h0.2021-01-01-00000.nc"
    with xr.open_dataset(path, decode_times=False) as ds:
        zwt = np.asarray(ds["ZWT"].values[:, 1], dtype=float)
        surface_water = np.asarray(ds["H2OSFC"].values[:, 1], dtype=float)
    return 100.0 * (-zwt + surface_water / 1000.0)


def main() -> None:
    data = pd.read_csv(REFERENCE, parse_dates=["date"])
    data = data.loc[data["date"].dt.month.between(5, 10)].copy()
    original_indices = data.index.to_numpy()
    for name, prefix in PREFIXES.items():
        data[name] = water_table(prefix)[original_indices]

    series = {
        "Observed": (data["observed_wt_cm"], "#1f1f1f", "-", 1.8),
        "JULES peat on": (data["JULES peat on"], "#2c6fba", "-", 1.55),
        "JULES peat off": (data["JULES peat off"], "#d27722", "-", 1.55),
    }
    plt.rcParams.update({"font.size": 10})
    fig, (rain_ax, wt_ax, slope_ax) = plt.subplots(
        3, 1, figsize=(13.5, 10), sharex=True,
        gridspec_kw={"height_ratios": [0.9, 3.1, 1.7], "hspace": 0.08},
    )
    rain_ax.bar(data["date"], data["forcing_precip_mm"], width=0.9,
                color="#8aabb6", edgecolor="none")
    rain_ax.set_ylabel("Rain\n(mm day$^{-1}$)")
    rain_ax.set_ylim(bottom=0)

    for name, (values, color, style, width) in series.items():
        wt_ax.plot(data["date"], values, color=color, linestyle=style,
                   linewidth=width, label=name)
        # A centered 7-day mean of daily WT change makes recession and
        # recharge rates visible without hiding the unfiltered WT above.
        slope = values.diff().rolling(7, center=True, min_periods=4).mean()
        slope_ax.plot(data["date"], slope, color=color, linestyle=style,
                      linewidth=width)

    wt_ax.set_ylabel("Water-table height above\nhollow surface (cm)")
    wt_ax.axhline(0, color="0.5", linewidth=0.8)
    wt_ax.legend(loc="lower left", ncol=3, frameon=False)
    slope_ax.set_ylabel("7-day mean WT change\n(cm day$^{-1}$)")
    slope_ax.axhline(0, color="0.5", linewidth=0.8)
    slope_ax.set_xlabel("2021")
    slope_ax.xaxis.set_major_locator(mdates.MonthLocator())
    slope_ax.xaxis.set_major_formatter(mdates.DateFormatter("%b"))
    wt_ax.set_ylim(-58, 15)
    slope_ax.set_ylim(-2.5, 3.0)
    for ax in (rain_ax, wt_ax, slope_ax):
        ax.set_xlim(pd.Timestamp("2021-05-01"), pd.Timestamp("2021-10-31"))
        ax.grid(color="0.88", linewidth=0.6)
        ax.set_axisbelow(True)
        ax.spines[["top", "right"]].set_visible(False)

    fig.suptitle("SPRUCE hollow: drawdown and rewetting with JULES peat on/off",
                 y=0.975, fontsize=14)
    fig.text(
        0.5, 0.012,
        "Weather dates aligned diagnostically; the model forcing file was not changed. "
        "2021 is year 7 of a nine-year replay from the same mature restart.",
        ha="center", fontsize=9, color="0.35",
    )
    fig.subplots_adjust(left=0.12, right=0.98, top=0.93, bottom=0.09,
                        hspace=0.09)
    ROOT.mkdir(parents=True, exist_ok=True)
    output = ROOT / "hollow_wt_drawdown_rewetting_2021.png"
    fig.savefig(output, dpi=190)
    print(output)


if __name__ == "__main__":
    main()
