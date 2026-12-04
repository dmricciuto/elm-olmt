#!/usr/bin/env python3
"""Plot SPRUCE MIP, pre-correction, and shared-precipitation forcing versions.

Inputs are read only. The 2024 all_hourly_orig.nc files are the original
uncorrected forcing; all_hourly.nc is the first processed version. The 2024
no-leap files precede the later shared-precipitation correction.
The 2015-2021 MIP comparison uses the local copies of Drive's drivers_plotXX.nc.
"""

from __future__ import annotations

import argparse
import csv
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.colors import TwoSlopeNorm
from netCDF4 import Dataset
import numpy as np
import pandas as pd


PLOTS = {
    "07": "TAMB", "06": "T0", "20": "T2.25", "13": "T4.50",
    "08": "T6.75", "17": "T9.00", "19": "T0 eCO₂",
    "11": "T2.25 eCO₂", "04": "T4.50 eCO₂", "16": "T6.75 eCO₂",
    "10": "T9.00 eCO₂",
}
VARS = [
    "TBOT", "RH", "FSDS", "FLDS", "WIND", "PSRF", "PRECTmms",
    "TSOIL_0", "TSOIL_10", "TSOIL_20", "TSOIL_200", "ZWT", "CO2",
    "SNOW_DEPTH", "QBOT", "VPD", "ZBOT", "PAR",
]
LABELS = {
    "TBOT": ("Air temperature", "°C"), "RH": ("Relative humidity", "%"),
    "FSDS": ("Downward shortwave radiation", "W m⁻²"),
    "FLDS": ("Downward longwave radiation", "W m⁻²"),
    "WIND": ("Wind speed", "m s⁻¹"), "PSRF": ("Surface pressure", "kPa"),
    "PRECTmms": ("Precipitation", "mm month⁻¹ / mm year⁻¹"),
    "TSOIL_0": ("Soil temperature 0 cm", "°C"),
    "TSOIL_10": ("Soil temperature 10 cm", "°C"),
    "TSOIL_20": ("Soil temperature 20 cm", "°C"),
    "TSOIL_200": ("Soil temperature 200 cm", "°C"),
    "ZWT": ("Water-table depth", "m"), "CO2": ("CO₂", "ppm"),
    "SNOW_DEPTH": ("Snow depth", "m"), "QBOT": ("Specific humidity", "g kg⁻¹"),
    "VPD": ("Vapor pressure deficit", "kPa"), "ZBOT": ("Reference height", "m"),
    "PAR": ("Photosynthetically active radiation", "μmol m⁻² s⁻¹"),
}
STEP_SECONDS = 1800.0
COLORS = {p: plt.cm.viridis(i / 10) for i, p in enumerate(PLOTS)}


def calendar(start_year: int, end_year: int) -> pd.DatetimeIndex:
    index = pd.date_range(f"{start_year}-01-01", f"{end_year+1}-01-01",
                          freq="30min", inclusive="left")
    return index[~((index.month == 2) & (index.day == 29))]


def convert(name: str, values: np.ndarray) -> np.ndarray:
    if name == "PRECTmms":
        return values * STEP_SECONDS
    if name == "TBOT" or name.startswith("TSOIL_"):
        return values - 273.15
    if name in ("PSRF", "VPD", "QBOT"):
        return values * (1e-3 if name in ("PSRF", "VPD") else 1e3)
    return values


def aggregates(path: Path, index: pd.DatetimeIndex) -> dict:
    if not path.is_file():
        raise FileNotFoundError(path)
    result = {}
    with Dataset(path) as ds:
        if len(ds.dimensions["DTIME"]) != len(index):
            raise ValueError(f"Unexpected time length in {path}")
        if not np.allclose(ds["DTIME"][:],
                           np.arange(len(index)) / 48 + 1 / 96, atol=1e-6):
            raise ValueError(f"Unexpected DTIME in {path}")
        for name in VARS:
            variable = ds[name]
            data = np.ma.filled(variable[0, :], np.nan).astype(float)
            data = convert(name, data)
            series = pd.Series(data, index=index)
            if name == "PRECTmms":
                monthly = series.resample("MS").sum(min_count=1)
                annual = series.resample("YS").sum(min_count=1)
            else:
                monthly = series.resample("MS").mean()
                annual = series.resample("YS").mean()
            result[name] = {
                "monthly": monthly,
                "annual": annual,
                "clim": monthly.groupby(monthly.index.month).mean(),
                "valid_fraction": float(np.isfinite(data).mean()),
            }
    return result


def read_versions(root: Path):
    full_index = calendar(2015, 2023)
    mip_index = calendar(2015, 2021)
    assert len(full_index) == 9 * 365 * 48
    assert len(mip_index) == 7 * 365 * 48
    versions = {"mip": {}, "raw": {}, "processed": {}, "pre": {}, "corrected": {}}
    for plot in PLOTS:
        paths = {
            "mip": root / f"plot{plot}/drivers_plot{plot}.nc",
            "raw": root / f"2024_version/plot{plot}/all_hourly_orig.nc",
            "processed": root / f"2024_version/plot{plot}/all_hourly.nc",
            "pre": root / f"2024_version_noleap/plot{plot}/all_hourly.nc",
            "corrected": root / (
                "2024_version_noleap_shared_precip_em1_p06_p07/"
                f"plot{plot}/all_hourly.nc"),
        }
        for key, path in paths.items():
            versions[key][plot] = aggregates(
                path, mip_index if key == "mip" else full_index)
        print(f"Read plot {plot}: {PLOTS[plot]}", flush=True)
    return versions


def write_csv(path: Path, rows: list[dict]):
    with path.open("w", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def tables(versions: dict, output: Path):
    rows = []
    comparison = []
    for version in versions:
        for plot, name in PLOTS.items():
            for variable in VARS:
                info = versions[version][plot][variable]
                for month, value in info["clim"].items():
                    rows.append(dict(version=version, plot=plot, treatment=name,
                                     variable=variable, statistic="monthly_climatology",
                                     period=int(month), value=float(value),
                                     unit=LABELS[variable][1]))
                for date, value in info["annual"].items():
                    rows.append(dict(version=version, plot=plot, treatment=name,
                                     variable=variable, statistic="annual",
                                     period=int(date.year), value=float(value),
                                     unit="mm year⁻¹" if variable == "PRECTmms"
                                     else LABELS[variable][1]))
    write_csv(output / "forcing_monthly_climatology_and_annual.csv", rows)
    for left, right, label, years in [
        ("mip", "raw", "MIP_to_raw_2024", range(2015, 2022)),
        ("raw", "processed", "raw_to_processed_2024", range(2015, 2024)),
        ("processed", "pre", "processed_to_noleap", range(2015, 2024)),
        ("pre", "corrected", "pre_to_shared_precip", range(2015, 2024)),
    ]:
        for plot, treatment in PLOTS.items():
            for variable in VARS:
                for year in years:
                    a = versions[left][plot][variable]["annual"].loc[f"{year}-01-01"]
                    b = versions[right][plot][variable]["annual"].loc[f"{year}-01-01"]
                    comparison.append(dict(comparison=label, plot=plot,
                                           treatment=treatment, variable=variable,
                                           year=year, before=float(a), after=float(b),
                                           change=float(b-a),
                                           unit="mm year⁻¹" if variable == "PRECTmms"
                                           else LABELS[variable][1]))
    write_csv(output / "forcing_annual_comparisons.csv", comparison)


def style_axis(ax, ylabel: str):
    ax.grid(True, color="0.88", linewidth=0.6)
    ax.set_ylabel(ylabel)


def baseline_pdf(versions: dict, output: Path, version: str, descriptor: str):
    last_year = 2021 if version == "mip" else 2023
    with PdfPages(output / f"{version}_seasonal_and_interannual_all_variables.pdf") as pdf:
        for variable in VARS:
            if variable == "PRECTmms" and version in ("raw", "pre"):
                fig, axes = plt.subplots(2, 2, figsize=(12, 8), constrained_layout=True)
                for plot, treatment in PLOTS.items():
                    data = versions[version][plot][variable]
                    column = 1 if plot == "10" else 0
                    style = "--" if "eCO₂" in treatment else "-"
                    axes[0, column].plot(data["clim"].index, data["clim"].values,
                                         color=COLORS[plot], linestyle=style,
                                         linewidth=1.7, label=treatment)
                    axes[1, column].plot(data["annual"].index.year,
                                         data["annual"].values,
                                         color=COLORS[plot], linestyle=style,
                                         linewidth=1.7, marker="o", markersize=2.5)
                for col in (0, 1):
                    axes[0, col].set_xticks(range(1, 13))
                    axes[0, col].set_xticklabels(
                        ["J", "F", "M", "A", "M", "J", "J", "A", "S", "O", "N", "D"])
                    axes[1, col].set_xticks(range(2015, 2024, 2))
                    axes[1, col].set_xlabel("Year")
                    style_axis(axes[0, col], "Monthly total (mm)")
                    style_axis(axes[1, col], "Annual total (mm)")
                axes[0, 0].set_title("Mean monthly cycle: 10 plots")
                axes[1, 0].set_title("Annual totals: 10 plots")
                axes[0, 1].set_title("T9 eCO₂ anomaly: monthly cycle")
                axes[1, 1].set_title("T9 eCO₂ anomaly: annual totals")
                fig.suptitle(f"SPRUCE precipitation: {descriptor}, 2015–{last_year}")
                fig.legend(*axes[0, 0].get_legend_handles_labels(),
                           loc="outside lower center", ncol=5, fontsize=7)
                pdf.savefig(fig)
                fig.savefig(output / f"{version}_PRECTmms.png", dpi=170)
                plt.close(fig)
                continue
            name, unit = LABELS[variable]
            fig, axes = plt.subplots(2, 1, figsize=(11, 8), constrained_layout=True)
            for plot, treatment in PLOTS.items():
                data = versions[version][plot][variable]
                style = "--" if "eCO₂" in treatment else "-"
                axes[0].plot(data["clim"].index, data["clim"].values,
                             color=COLORS[plot], linestyle=style, linewidth=1.7,
                             label=treatment)
                axes[1].plot(data["annual"].index.year, data["annual"].values,
                             color=COLORS[plot], linestyle=style, linewidth=1.7,
                             marker="o", markersize=2.5)
            axes[0].set_xticks(range(1, 13))
            axes[0].set_xticklabels(["J", "F", "M", "A", "M", "J", "J", "A", "S", "O", "N", "D"])
            axes[0].set_title(f"Mean monthly cycle, 2015–{last_year}")
            axes[1].set_title("Annual mean" if variable != "PRECTmms" else "Annual total")
            axes[1].set_xticks(range(2015, last_year+1))
            axes[1].set_xlabel("Year")
            style_axis(axes[0], "Monthly total (mm)" if variable == "PRECTmms" else unit)
            style_axis(axes[1], "Annual total (mm)" if variable == "PRECTmms" else unit)
            fig.suptitle(f"SPRUCE forcing {descriptor}: {name}", fontsize=14)
            fig.legend(*axes[0].get_legend_handles_labels(), loc="outside lower center",
                       ncol=6, fontsize=8)
            pdf.savefig(fig)
            if variable in ("TBOT", "PRECTmms", "FSDS", "ZWT"):
                fig.savefig(output / f"{version}_{variable}.png", dpi=170)
            plt.close(fig)


def difference_matrix(versions, left, right, variable, stat, periods):
    matrix = np.empty((len(PLOTS), len(periods)))
    for row, plot in enumerate(PLOTS):
        a = versions[left][plot][variable][stat]
        b = versions[right][plot][variable][stat]
        if stat == "annual":
            matrix[row, :] = [float(b.loc[f"{year}-01-01"] - a.loc[f"{year}-01-01"])
                              for year in periods]
        else:
            matrix[row, :] = [float(b.loc[month] - a.loc[month]) for month in periods]
    return matrix


def heatmap(ax, matrix, periods, unit, title):
    actual_max = np.nanmax(np.abs(matrix))
    vmax = np.nanpercentile(np.abs(matrix), 95)
    if not np.isfinite(vmax) or vmax == 0:
        vmax = 1.0
    im = ax.imshow(matrix, aspect="auto", cmap="RdBu_r",
                   norm=TwoSlopeNorm(vmin=-vmax, vcenter=0, vmax=vmax))
    ax.set_xticks(np.arange(len(periods)), labels=periods)
    ax.set_yticks(np.arange(len(PLOTS)), labels=list(PLOTS.values()), fontsize=8)
    ax.set_title(title)
    suffix = f"; colors clipped at ±{vmax:.2g}, max |Δ|={actual_max:.2g}" if actual_max > vmax else ""
    ax.figure.colorbar(im, ax=ax, shrink=0.78,
                       label=f"After − before ({unit}){suffix}")


def comparison_pdf(versions, output, left, right, filename, years, title,
                   variables=VARS):
    with PdfPages(output / filename) as pdf:
        for variable in variables:
            name, unit = LABELS[variable]
            fig, axes = plt.subplots(2, 2, figsize=(13, 10), constrained_layout=True)
            for plot in ("07", "06"):
                for version, style in ((left, "--"), (right, "-")):
                    data = versions[version][plot][variable]
                    if version == right and years.stop == 2022:
                        monthly = data["monthly"].loc["2015":"2021"]
                        clim = monthly.groupby(monthly.index.month).mean()
                    else:
                        clim = data["clim"]
                    annual = data["annual"].loc[str(years.start):str(years.stop-1)]
                    label = f"{PLOTS[plot]}: {version}"
                    axes[0, 0].plot(clim.index, clim.values, linestyle=style,
                                    color=COLORS[plot], label=label)
                    axes[0, 1].plot(annual.index.year, annual.values, linestyle=style,
                                    color=COLORS[plot], marker="o", markersize=3)
            axes[0, 0].set_xticks(range(1, 13))
            axes[0, 0].set_title("Monthly climatology, TAMB and T0")
            axes[0, 1].set_title("Annual mean/total, TAMB and T0")
            axes[0, 1].set_xticks(list(years))
            axes[0, 0].legend(fontsize=8)
            style_axis(axes[0, 0], "Monthly total (mm)" if variable == "PRECTmms" else unit)
            style_axis(axes[0, 1], "Annual total (mm)" if variable == "PRECTmms" else unit)
            monthly_diff = difference_matrix(versions, left, right, variable,
                                             "clim", list(range(1, 13)))
            if left == "mip":
                monthly_diff = np.empty_like(monthly_diff)
                for i, plot in enumerate(PLOTS):
                    a = versions[left][plot][variable]["clim"]
                    b_month = versions[right][plot][variable]["monthly"].loc["2015":"2021"]
                    b = b_month.groupby(b_month.index.month).mean()
                    monthly_diff[i] = (b-a).to_numpy()
            annual_diff = difference_matrix(versions, left, right, variable,
                                            "annual", list(years))
            month_unit = "mm month⁻¹" if variable == "PRECTmms" else unit
            year_unit = "mm year⁻¹" if variable == "PRECTmms" else unit
            heatmap(axes[1, 0], monthly_diff, list(range(1, 13)), month_unit,
                    "Monthly change across all 11 plots")
            heatmap(axes[1, 1], annual_diff, list(years), year_unit,
                    "Annual change across all 11 plots")
            fig.suptitle(f"{title}: {name} (2015–{years.stop-1})", fontsize=14)
            pdf.savefig(fig)
            if variable in ("TBOT", "PRECTmms", "FSDS", "ZWT"):
                fig.savefig(output / f"{left}_vs_{right}_{variable}.png", dpi=150)
            plt.close(fig)


def summarize_changes(versions, output):
    for left, right in (("mip", "raw"), ("raw", "processed"),
                        ("processed", "pre"), ("pre", "corrected")):
        lines = []
        for variable in VARS:
            changes = []
            for plot in PLOTS:
                a = versions[left][plot][variable]["monthly"]
                b = versions[right][plot][variable]["monthly"]
                if left == "mip":
                    b = b.loc["2015":"2021"]
                changes.extend((b-a).to_numpy())
            changes = np.asarray(changes)
            lines.append(dict(variable=variable, description=LABELS[variable][0],
                              changed_months=int(np.sum(np.abs(changes) > 1e-10)),
                              total_plot_months=len(changes),
                              max_abs_monthly_change=float(np.nanmax(np.abs(changes))),
                              monthly_unit=("mm month⁻¹" if variable == "PRECTmms"
                                            else LABELS[variable][1])))
        write_csv(output / f"{left}_vs_{right}_change_summary.csv", lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-root", type=Path,
                        default=Path("/Users/zdr/models/inputdata/SPRUCE_data"))
    parser.add_argument("--output", type=Path,
                        default=Path("/Users/zdr/models/output/spruce_forcing_versions_20261113"))
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    versions = read_versions(args.input_root)
    tables(versions, args.output)
    baseline_pdf(versions, args.output, "mip", "from the 2015–2021 MIP files")
    baseline_pdf(versions, args.output, "raw", "before 2024 corrections")
    baseline_pdf(versions, args.output, "pre", "before shared-precipitation correction")
    comparison_pdf(versions, args.output, "mip", "raw",
                   "mip_vs_2024_original_2015_2021_all_variables.pdf",
                   range(2015, 2022), "MIP versus 2024 original forcing")
    comparison_pdf(versions, args.output, "raw", "processed",
                   "2024_original_vs_processed_2015_2023_all_variables.pdf",
                   range(2015, 2024), "2024 original versus processed forcing")
    comparison_pdf(versions, args.output, "processed", "pre",
                   "2024_processed_vs_noleap_2015_2023_all_variables.pdf",
                   range(2015, 2024), "2024 processed versus later no-leap forcing")
    comparison_pdf(versions, args.output, "pre", "corrected",
                   "precorrection_vs_corrected_2015_2023_precipitation.pdf",
                   range(2015, 2024), "Before versus after shared precipitation",
                   variables=["PRECTmms"])
    summarize_changes(versions, args.output)
    (args.output / "README.md").write_text(
        "# SPRUCE forcing version comparison\n\n"
        "Raw means 2024_version/plotXX/all_hourly_orig.nc; processed means "
        "2024_version/plotXX/all_hourly.nc. Pre means the same plot's 2024 "
        "no-leap forcing before the EM1/plot06/plot07 shared-precipitation "
        "change; corrected means the corresponding shared-precipitation file. "
        "MIP refers to the local "
        "2015–2021 drivers_plotXX.nc copies matching the 11 names and file "
        "sizes listed in the linked Drive netcdf folder; byte identity to "
        "Drive was not verified.\n\n"
        "All 18 time-varying fields are shown. Static coordinates and year "
        "metadata are excluded. Monthly climatology averages the monthly "
        "values across years. Precipitation is summed as mm per month or year; "
        "all other fields are time means. Model timestamps use the no-leap "
        "calendar and original forcing time axis. Missing values remain missing. "
        "Comparisons use only 2015–2021 for MIP and 2015–2023 for later "
        "versions. The original-to-processed, processed-to-no-leap, and "
        "pre-to-shared changes are separate PDFs. The processed-to-no-leap "
        "files differ materially for several fields, so they should not be "
        "treated as a simple re-encoding.\n",
        encoding="utf-8")
    print(f"Wrote plots and tables to {args.output}")


if __name__ == "__main__":
    main()
