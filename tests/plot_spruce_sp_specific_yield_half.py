"""Summarize the one-year paired peat specific-yield sensitivity."""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


def main() -> None:
    root = Path("test_runs/SPRSP_SYHALF_20261026")
    daily = []
    events = []
    for member in (1, 2):
        folder = root / f"member{member}"
        daily.append(pd.read_csv(folder / "rain_wt_daily_weather_aligned_2021.csv",
                                 parse_dates=["date"]))
        events.append(pd.read_csv(folder / "rain_wt_events_weather_aligned_2021.csv",
                                  parse_dates=["date"]))
    reference, half = daily
    reference_events, half_events = events
    mask = reference["date"].dt.month.between(5, 10)
    ref = reference.loc[mask]
    reduced = half.loc[mask]
    fig, axes = plt.subplots(3, 1, figsize=(12, 10),
                             gridspec_kw={"height_ratios": [1, 2, 1.4]})
    axes[0].bar(ref["date"], ref["forcing_precip_mm"], width=1,
                color="#4a8bad")
    axes[0].set_ylabel("Source rain\n(mm day$^{-1}$)")
    axes[1].plot(ref["date"], ref["observed_wt_cm"], color="black",
                 linewidth=1.3, label="Observed hollow")
    axes[1].plot(ref["date"], ref["model_wt_cm"], color="#d95f02",
                 linewidth=1.2, label="ELM specific yield 1.0×")
    axes[1].plot(reduced["date"], reduced["model_wt_cm"], color="#1b9e77",
                 linewidth=1.2, label="ELM specific yield 0.5×")
    axes[1].set_ylabel("Hollow water-table height (cm)")
    axes[1].legend(frameon=False, ncol=2)
    for ax in axes[:2]:
        ax.set_xlim(pd.Timestamp("2021-05-01"), pd.Timestamp("2021-10-31"))
        ax.xaxis.set_major_locator(mdates.MonthLocator())
        ax.xaxis.set_major_formatter(mdates.DateFormatter("%b"))
        ax.grid(color="0.87", linewidth=.5)
    x = np.arange(len(reference_events))
    w = .27
    axes[2].bar(x - w, reference_events["observed_rise_cm"], width=w,
                color="black", label="Observed")
    axes[2].bar(x, reference_events["model_rise_cm"], width=w,
                color="#d95f02", label="ELM 1.0×")
    axes[2].bar(x + w, half_events["model_rise_cm"], width=w,
                color="#1b9e77", label="ELM 0.5×")
    axes[2].set_xticks(x, reference_events["date"].dt.strftime("%b %d"))
    axes[2].set_ylabel("Three-day storm WT rise (cm)")
    axes[2].legend(frameon=False, ncol=3)
    axes[2].grid(axis="y", color="0.87", linewidth=.5)
    fig.suptitle("SPRUCE SP peat specific-yield sensitivity, 2021")
    fig.text(.5, .015,
             "Weather dates corrected for the diagnosed forcing leap-day indexing; "
             "model forcing itself was not changed.",
             ha="center", fontsize=9)
    fig.tight_layout(rect=[0, .035, 1, .97])
    target = root / "specific_yield_half_2021.png"
    fig.savefig(target, dpi=180)
    print(target)


if __name__ == "__main__":
    main()
