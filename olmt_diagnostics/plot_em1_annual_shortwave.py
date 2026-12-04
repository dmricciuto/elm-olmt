#!/usr/bin/env python3
"""Plot annual mean shortwave from the latest local SPRUCE EM1 L1 file."""

from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


SOURCE = Path("/Users/zdr/models/inputdata/SPRUCE_data/ftp_em1/EM_2015-2023_L1.csv")
OUTPUT = Path("/Users/zdr/models/output/spruce_em1_radiation_20261113")
VARIABLES = {
    "SPN1_Total_Avg": ("SPN1 total shortwave", "#1769aa"),
    "SPN1_Diffuse_Avg": ("SPN1 diffuse shortwave", "#e07a1f"),
    "Sw_top": ("Sw_top", "#15805d"),
    "Sw_bottom": ("Sw_bottom", "#8a63a8"),
}


def main() -> None:
    OUTPUT.mkdir(parents=True, exist_ok=True)
    data = pd.read_csv(SOURCE, skiprows=[1, 2], low_memory=False,
                       usecols=["TIMESTAMP", *VARIABLES])
    data["TIMESTAMP"] = pd.to_datetime(data["TIMESTAMP"], errors="coerce")
    for name in VARIABLES:
        data[name] = pd.to_numeric(data[name], errors="coerce")
        data.loc[~np.isfinite(data[name]), name] = np.nan
    data = data.dropna(subset=["TIMESTAMP"])
    data["year"] = data["TIMESTAMP"].dt.year
    years = np.arange(2015, 2024)
    annual = data.groupby("year").agg(
        **{name + "_mean": (name, "mean") for name in VARIABLES},
        **{name + "_coverage": (name, lambda x: x.notna().mean()) for name in VARIABLES},
    ).reindex(years)
    annual.index.name = "year"
    annual.to_csv(OUTPUT / "em1_annual_shortwave_2015_2023.csv", float_format="%.4f")

    fig, axes = plt.subplots(2, 1, figsize=(11, 8), sharex=True, constrained_layout=True)
    for ax, names, title in (
        (axes[0], ("SPN1_Total_Avg", "SPN1_Diffuse_Avg"),
         "SPN1 total and diffuse shortwave"),
        (axes[1], ("Sw_top", "Sw_bottom"), "EM1 Sw_top and Sw_bottom"),
    ):
        for name in names:
            label, color = VARIABLES[name]
            mean = annual[name + "_mean"]
            coverage = annual[name + "_coverage"]
            ax.plot(years, mean, color=color, marker="o", linewidth=2,
                    label=label)
            for year, value, cov in zip(years, mean, coverage):
                if np.isfinite(value):
                    ax.annotate(f"{cov:.0%}", (year, value), xytext=(0, 8),
                                textcoords="offset points", ha="center",
                                fontsize=7, color=color)
        ax.set_title(title)
        ax.set_ylabel("Annual mean (W m⁻²)")
        ax.grid(True, alpha=0.28)
        ax.legend()
    axes[-1].set_xticks(years)
    axes[-1].set_xlabel("Year")
    fig.suptitle("SPRUCE EM1 measured shortwave radiation, 2015–2023\n"
                 "Labels show valid half-hourly data coverage", fontsize=14)
    fig.savefig(OUTPUT / "em1_annual_shortwave_2015_2023.png", dpi=180)
    fig.savefig(OUTPUT / "em1_annual_shortwave_2015_2023.pdf")
    plt.close(fig)

    (OUTPUT / "README.md").write_text(
        "# SPRUCE EM1 annual shortwave\n\n"
        f"Source: `{SOURCE}` (the newest local EM1 file found), with half-hourly "
        "records from 2015-01-01 through 2023-12-31. The file has no measured "
        "PAR field, so this figure shows shortwave instead. SPN1 Total and "
        "Diffuse are pyranometer shortwave outputs; `Sw_top` and `Sw_bottom` "
        "retain the source column names. The CSV has three header rows; the "
        "analysis uses the first row for variable names and the third row as "
        "the data start, coercing nonnumeric values and infinities to missing. "
        "Annual means are arithmetic means of valid half-hour records, including "
        "night records. Labels give valid-record coverage per year and series.\n\n"
        "SPN1 is a broadband solar pyranometer, not a PAR sensor. Its total "
        "shortwave should not be read as PAR without a separately justified "
        "spectral conversion.\n", encoding="utf-8")
    print(annual.round(3).to_string())
    print(f"Wrote {OUTPUT}")


if __name__ == "__main__":
    main()
