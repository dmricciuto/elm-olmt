"""Check forcing alignment and hollow water-table responses to SPRUCE rain events."""

from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import xarray as xr

from olmt_diagnostics.spruce import read_water_table_observations


def forcing_daily(path: Path) -> tuple[pd.DataFrame, bool]:
    with xr.open_dataset(path, decode_times=False) as ds:
        hourly = np.asarray(ds["PRECTmms"].values[0], dtype=float)
        calendar_corrected = "calendar_correction" in ds.attrs
    dates = pd.date_range("2015-01-01", "2023-12-31", freq="D")
    dates = dates[~((dates.month == 2) & (dates.day == 29))]
    if hourly.size != len(dates) * 48:
        raise ValueError("Forcing is not nine 365-day years of half-hourly data")
    return (pd.DataFrame({"date": dates, "forcing_precip_mm":
                          hourly.reshape(-1, 48).sum(axis=1) * 1800.0}),
            calendar_corrected)


def source_calendar_date(nominal_date: pd.Timestamp) -> pd.Timestamp:
    """Map a no-leap file record to the Gregorian date used by its source script.

    This diagnoses the current source-indexing bug; it is NOT a forcing fix.
    """
    day = nominal_date.dayofyear - 1
    if nominal_date.is_leap_year and nominal_date.month >= 3:
        day -= 1
    index = (nominal_date.year - 2015) * 365 + day
    return pd.Timestamp("2015-01-01") + pd.Timedelta(days=index)


def model_daily(run_root: Path, case_prefix: str, member: int, year: int,
                case_name: str | None = None) -> pd.DataFrame:
    case = case_name or f"{case_prefix}_US-SPR_ICBELMBC_TAMB"
    path = run_root / case / f"g{member:05d}" / f"{case}.elm.h0.{year}-01-01-00000.nc"
    with xr.open_dataset(path, decode_times=False) as ds:
        # ELM h0 daily records are stamped at the END of their averaging day.
        date = pd.to_datetime(ds["mcdate"].values.astype(str), format="%Y%m%d") \
               - pd.Timedelta(days=1)
        col = 1  # hollow in this three-topounit SP run
        get = lambda name: np.asarray(ds[name].values[:, col], dtype=float)
        data = {
            "date": date,
            "model_precip_mm": (get("RAIN") + get("SNOW")) * 86400,
            "model_wt_cm": (-get("ZWT") + get("H2OSFC") / 1000) * 100,
            "recharge_mm": get("QCHARGE") * 86400,
            "drainage_mm": get("QDRAI") * 86400,
            "lateral_mm": get("QFLX_LAT_AQU") * 86400,
            "runoff_mm": get("QOVER") * 86400,
        }
    return pd.DataFrame(data)


def event_rows(frame: pd.DataFrame, rain_cutoff: float = 10) -> pd.DataFrame:
    """Measure day-before to two-days-after rises, for separated rain peaks."""
    rain = frame["forcing_precip_mm"].to_numpy()
    candidates = np.flatnonzero(rain >= rain_cutoff)
    candidates = sorted(candidates, key=lambda i: rain[i], reverse=True)
    chosen: list[int] = []
    for i in candidates:
        if i < 1 or i + 2 >= len(frame) or any(abs(i - j) <= 4 for j in chosen):
            continue
        if not pd.Timestamp(frame.iloc[i]["date"]).month in range(5, 11):
            continue
        if not np.isfinite(frame.loc[[i - 1, i + 2], "observed_wt_cm"]).all():
            continue
        chosen.append(i)
    rows = []
    for i in sorted(chosen):
        rows.append({
            "date": frame.iloc[i]["date"],
            "rain_day_mm": rain[i],
            "rain_3day_mm": rain[i:i + 3].sum(),
            "observed_rise_cm": frame.iloc[i + 2]["observed_wt_cm"]
                                - frame.iloc[i - 1]["observed_wt_cm"],
            "model_rise_cm": frame.iloc[i + 2]["model_wt_cm"]
                             - frame.iloc[i - 1]["model_wt_cm"],
            "recharge_3day_mm": frame.iloc[i:i + 3]["recharge_mm"].sum(),
            "drainage_3day_mm": frame.iloc[i:i + 3]["drainage_mm"].sum(),
            "lateral_3day_mm": frame.iloc[i:i + 3]["lateral_mm"].sum(),
            "runoff_3day_mm": frame.iloc[i:i + 3]["runoff_mm"].sum(),
        })
    return pd.DataFrame(rows)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-root", type=Path, required=True)
    parser.add_argument("--forcing", type=Path, required=True)
    parser.add_argument("--observations", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--case-prefix", default="SPRSPMBB4_20261026")
    parser.add_argument("--case-name", default=None)
    parser.add_argument("--member", type=int, default=1)
    parser.add_argument("--year", type=int, default=2021)
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    model = model_daily(args.run_root, args.case_prefix, args.member, args.year,
                        args.case_name)
    forcing, calendar_corrected = forcing_daily(args.forcing)
    obs = read_water_table_observations(args.observations, args.year, args.year)
    obs = obs[["date", "TAMB"]].rename(columns={"TAMB": "observed_wt_cm"})
    obs["observed_wt_cm"] *= 100
    frame = model.merge(forcing, on="date", validate="one_to_one")
    print("Forcing vs model daily precipitation, offset in model days:")
    for lag in range(-2, 3):
        shifted = frame["model_precip_mm"].shift(lag)
        print(lag, "corr", frame["forcing_precip_mm"].corr(shifted),
              "MAE", (frame["forcing_precip_mm"] - shifted).abs().mean())
    frame["nominal_model_date"] = frame["date"]
    if not calendar_corrected:
        frame["date"] = frame["date"].map(source_calendar_date)
    frame = frame.merge(obs, on="date", how="left", validate="one_to_one")
    frame.to_csv(args.output_dir / f"rain_wt_daily_weather_aligned_{args.year}.csv",
                 index=False)
    print("Rain versus daily WT-height change (positive lag = WT response later):")
    growing = frame[frame["date"].dt.month.between(5, 10)]
    for label in ("observed_wt_cm", "model_wt_cm"):
        change = growing[label].diff()
        print(label, {lag: round(growing["forcing_precip_mm"].corr(
            change.shift(-lag)), 3) for lag in range(-3, 4)})
    all_obs = read_water_table_observations(args.observations, 2015, 2023)
    all_obs = all_obs[["date", "TAMB"]].rename(columns={"TAMB": "observed_wt_cm"})
    all_obs["observed_wt_cm"] *= 100
    all_years = forcing.merge(all_obs, on="date", how="left")
    print("Observed WT/rain correlation by forcing year (May-Oct; lag -2..+2):")
    for year, subset in all_years.groupby(all_years["date"].dt.year):
        subset = subset[subset["date"].dt.month.between(5, 10)]
        change = subset["observed_wt_cm"].diff()
        print(year, {lag: round(subset["forcing_precip_mm"].corr(
            change.shift(-lag)), 3) for lag in range(-2, 3)})
    forcing_actual = forcing.copy()
    if not calendar_corrected:
        forcing_actual["date"] = forcing_actual["date"].map(source_calendar_date)
    actual_years = forcing_actual.merge(all_obs, on="date", how="left")
    print("After mapping the forcing contents to their actual Gregorian dates:")
    for year, subset in actual_years.groupby(actual_years["date"].dt.year):
        subset = subset[subset["date"].dt.month.between(5, 10)]
        change = subset["observed_wt_cm"].diff()
        print(year, {lag: round(subset["forcing_precip_mm"].corr(
            change.shift(-lag)), 3) for lag in range(-2, 3)})
    events = event_rows(frame)
    events.to_csv(args.output_dir / f"rain_wt_events_weather_aligned_{args.year}.csv",
                  index=False)
    print(events.to_string(index=False, float_format=lambda x: f"{x:.2f}"))

    fig, axes = plt.subplots(3, 1, figsize=(12, 9), sharex=True,
                             gridspec_kw={"height_ratios": [1, 2, 1]})
    axes[0].bar(frame["date"], frame["forcing_precip_mm"], width=1,
                color="#4386b1", label="Forcing")
    axes[0].plot(frame["date"], frame["model_precip_mm"], color="#b25428",
                 linewidth=.75, label="ELM hollow")
    axes[0].set_ylabel("Precipitation\n(mm day$^{-1}$)")
    axes[0].legend(frameon=False, ncol=2)
    axes[1].plot(frame["date"], frame["observed_wt_cm"], color="black",
                 linewidth=1.2, label="Observed hollow")
    axes[1].plot(frame["date"], frame["model_wt_cm"], color="#b25428",
                 linewidth=1.2, label="ELM hollow")
    axes[1].set_ylabel("Water-table height above hollow (cm)")
    axes[1].legend(frameon=False)
    axes[2].plot(frame["date"], frame["recharge_mm"], label="QCHARGE")
    axes[2].plot(frame["date"], frame["drainage_mm"], label="QDRAI")
    axes[2].plot(frame["date"], frame["lateral_mm"], label="Lateral")
    axes[2].set_ylabel("ELM flux (mm day$^{-1}$)")
    axes[2].legend(frameon=False, ncol=3)
    for ax in axes:
        ax.set_xlim(pd.Timestamp(f"{args.year}-05-01"), pd.Timestamp(f"{args.year}-10-31"))
        ax.grid(color="0.87", linewidth=.5)
    axes[2].xaxis.set_major_locator(mdates.MonthLocator())
    axes[2].xaxis.set_major_formatter(mdates.DateFormatter("%b"))
    fig.suptitle(f"SPRUCE ambient: rain/WT on actual source-weather dates ({args.year}, member {args.member})")
    fig.tight_layout()
    fig.savefig(args.output_dir / f"rain_wt_events_weather_aligned_{args.year}.png",
                dpi=180)
    plt.close(fig)


if __name__ == "__main__":
    main()
