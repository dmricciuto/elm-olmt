#!/usr/bin/env python3
"""Plot Marcell S2/S5/NADP daily gauges against SPRUCE and Daymet forcing."""

from __future__ import annotations

import zipfile
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from netCDF4 import Dataset
import numpy as np
import pandas as pd


ROOT = Path("/Users/zdr/models")
ARCHIVE = Path("/Users/zdr/Downloads/edi.563.7.zip")
SPRUCE = ROOT / "inputdata/SPRUCE_data/2024_version_noleap_shared_precip_em1_p06_p07/plot07/all_hourly.nc"
DAYMET = ROOT / "output/spruce_forcing_vs_daymet_era5_20261113/spruce_daymet_era5_2015_2023_3hourly.nc"
OUT = ROOT / "output/marcell_daily_precip_20261113"
GAUGES = {"South_PCP": ("S2 South gauge", "#19589f"),
          "North_PCP": ("S5 North gauge", "#d47d1e"),
          "NADP_PCP": ("NADP gauge", "#7d55a8")}


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(ARCHIVE) as archive:
        data_member = next(name for name in archive.namelist()
                           if name.endswith("MEF_precipitation_daily.csv"))
        gauges = pd.read_csv(archive.open(data_member),
                             parse_dates=["DATE"]).set_index("DATE")
    gauges = gauges.loc["2015":"2023"].copy()
    # The USDA archive reports daily gauge sums in centimetres.
    for field in GAUGES:
        gauges[field] *= 10.0
    with Dataset(SPRUCE) as source:
        values = np.ma.filled(source["PRECTmms"][0, :], np.nan)
        assert values.size == 9 * 365 * 48
        spruce = pd.Series(values.reshape(9 * 365, 48).sum(axis=1) * 1800,
                           index=pd.date_range("2015-01-01", "2023-12-31", freq="D").difference(
                               pd.to_datetime(["2016-02-29", "2020-02-29"])))
    with Dataset(DAYMET) as source:
        values = np.ma.filled(source["PRECTmms"][0, :], np.nan)
        assert values.size == 9 * 365 * 8
        daymet = pd.Series(values.reshape(9 * 365, 8).sum(axis=1) * 10800,
                           index=spruce.index)
    daily = pd.DataFrame(index=pd.date_range("2015-01-01", "2023-12-31", freq="D"))
    daily["SPRUCE_shared_precip_mm"] = spruce
    daily["Daymet_ERA5_mm"] = daymet
    for field in GAUGES:
        daily[field + "_mm"] = gauges[field]
    for field in ("South_Flag", "North_Flag", "NADP_Flag"):
        daily[field] = gauges[field]
    daily.index.name = "date"
    daily.to_csv(OUT / "marcell_daily_precip_2015_2023_comparison.csv")
    summary = daily.groupby(daily.index.year).agg({
        "SPRUCE_shared_precip_mm": "sum", "Daymet_ERA5_mm": "sum",
        **{f + "_mm": "sum" for f in GAUGES},
        **{f: "mean" for f in ("South_Flag", "North_Flag", "NADP_Flag")},
    })
    summary.index.name = "year"
    summary.to_csv(OUT / "marcell_annual_precip_2015_2023.csv")

    with PdfPages(OUT / "marcell_daily_precip_2015_2023.pdf") as pdf:
        fig, axes = plt.subplots(9, 2, figsize=(17, 30), sharex=False,
                                 constrained_layout=True)
        for row, year in enumerate(range(2015, 2024)):
            sub = daily.loc[str(year)]
            left, right = axes[row]
            left.vlines(sub.index, 0, sub["South_PCP_mm"], color="#19589f",
                        alpha=0.72, linewidth=0.65, label="S2 gauge")
            left.plot(sub.index, sub["SPRUCE_shared_precip_mm"], color="#16825d",
                      linewidth=0.7, alpha=0.8, label="SPRUCE shared forcing")
            left.set_title(f"{year} daily precipitation")
            left.set_ylabel("mm day⁻¹")
            for field, (label, color) in GAUGES.items():
                right.plot(sub.index, sub[field + "_mm"].rolling(14, min_periods=14).sum(),
                           color=color, linewidth=1.3, label=label)
            right.plot(sub.index, sub["SPRUCE_shared_precip_mm"].rolling(14, min_periods=14).sum(),
                       color="#16825d", linewidth=1.4, label="SPRUCE shared forcing")
            right.plot(sub.index, sub["Daymet_ERA5_mm"].rolling(14, min_periods=14).sum(),
                       color="black", linewidth=1.1, alpha=0.75, label="Daymet–ERA5")
            right.set_title(f"{year} rolling 14-day precipitation")
            right.set_ylabel("mm per 14 days")
            for ax in (left, right):
                ax.grid(True, alpha=0.25)
                ax.xaxis.set_major_locator(mdates.MonthLocator(interval=2))
                ax.xaxis.set_major_formatter(mdates.DateFormatter("%b"))
                ax.set_xlim(pd.Timestamp(f"{year}-01-01"), pd.Timestamp(f"{year}-12-31"))
        handles, labels = axes[0, 1].get_legend_handles_labels()
        fig.legend(handles, labels, loc="outside lower center", ncol=5, fontsize=9)
        fig.suptitle("Marcell Experimental Forest daily precipitation: gauges and forcing",
                     fontsize=15)
        pdf.savefig(fig)
        fig.savefig(OUT / "marcell_daily_precip_2015_2023.png", dpi=150)
        plt.close(fig)

    fig, ax = plt.subplots(figsize=(11, 5.5), constrained_layout=True)
    for field, (label, color) in GAUGES.items():
        ax.plot(summary.index, summary[field + "_mm"], color=color, marker="o",
                linewidth=2, label=label)
    ax.plot(summary.index, summary["SPRUCE_shared_precip_mm"], color="#16825d",
            marker="s", linewidth=2, label="SPRUCE shared forcing")
    ax.plot(summary.index, summary["Daymet_ERA5_mm"], color="black",
            marker="^", linewidth=2, label="Daymet–ERA5")
    ax.set(title="Annual precipitation at Marcell / SPRUCE", xlabel="Year",
           ylabel="mm year⁻¹", xticks=range(2015, 2024))
    ax.grid(True, alpha=0.25)
    ax.legend(ncol=2)
    ax.axvspan(2019.5, 2023.5, color="0.9", alpha=0.45)
    fig.savefig(OUT / "marcell_annual_precip_2015_2023.png", dpi=180)
    fig.savefig(OUT / "marcell_annual_precip_2015_2023.pdf")
    plt.close(fig)
    (OUT / "README.md").write_text(
        "# Marcell daily precipitation comparison\n\n"
        "Gauge source: EDI package edi.563.7, DOI "
        "https://doi.org/10.6073/pasta/8fa8a0d6c2d36561b048291ddab9beed. "
        "The EDI ZIP is `/Users/zdr/Downloads/edi.563.7.zip`; its daily "
        "record extends through 2025-09-16. "
        "Its South=S2, North=S5 and NADP daily values are in cm and were "
        "converted to mm. South_Flag, North_Flag, and NADP_Flag in the CSV "
        "are the fraction of each day interpolated from other stations.\n\n"
        "SPRUCE is the TAMB shared-precipitation forcing; Daymet–ERA5 is the "
        "SPRUCE grid cell extracted earlier. Both are 365-day model calendars; "
        "Feb 29 has a gauge value but no model forcing value in the daily "
        "comparison. The requested DOI edition is used for the full 2015–2023 "
        "gauge period.\n", encoding="utf-8")
    print(summary.round(1).to_string())
    print(f"Wrote plots to {OUT}")


if __name__ == "__main__":
    main()
