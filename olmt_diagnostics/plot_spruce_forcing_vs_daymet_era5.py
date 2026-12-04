#!/usr/bin/env python3
"""Compare annual SPRUCE forcing products to the SPRUCE Daymet–ERA5 cell.

The reference is the exact SPRUCE row of the locally reduced copy of the
Pathfinder Daymet_ERA5_TESSFA1 cpl_bypass forcing (full-source zero-based
grid index 265563). Seven directly shared meteorological fields are compared.
"""

from __future__ import annotations

import argparse
import csv
import zipfile
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.colors import TwoSlopeNorm
from netCDF4 import Dataset
import numpy as np
import pandas as pd

from plot_spruce_forcing_versions import LABELS, PLOTS, read_versions


VARIABLES = ["TBOT", "QBOT", "PSRF", "FSDS", "FLDS", "WIND", "PRECTmms"]
VERSIONS = ["mip", "raw", "processed", "pre", "corrected"]
VERSION_LABELS = {
    "mip": "MIP (2015–21)",
    "raw": "2024 original",
    "processed": "2024 processed",
    "pre": "Later no-leap",
    "corrected": "Shared precipitation",
}
COLORS = {"mip": "#777777", "raw": "#cc5500", "processed": "#2369a3",
          "pre": "#7a55a0", "corrected": "#088564"}
ROOT = Path("/Users/zdr/models/inputdata/atm/datm7/Daymet_ERA5_TESSFA1/cpl_bypass_5sites")
FULL_SOURCE = ("/projects/hpcl-cli185/world-shared/e3sm/inputdata/atm/datm7/"
               "Daymet_ERA5_TESSFA1/cpl_bypass_full")
YEARS = np.arange(2015, 2024)
BOG_LAKE_ARCHIVE = Path("/Users/zdr/models/inputdata/atm/datm7/CLM1PT_data/fluxnet_shttle/1x1pt_US-MBP_20261028/raw/AMF_US-MBP_FLUXNET_2009-2024_v1.3_r1.zip")
POINTS_PER_YEAR = 365 * 8
START = (2015 - 1980) * POINTS_PER_YEAR
END = (2024 - 1980) * POINTS_PER_YEAR


def source_path(root: Path, name: str) -> Path:
    return root / f"Daymet_ERA5_TESSFA.4km_{name}_1980-2023_z01.nc"


def convert(name: str, values: np.ndarray) -> np.ndarray:
    if name == "TBOT":
        return values - 273.15
    if name in ("PSRF", "QBOT"):
        return values * (1e-3 if name == "PSRF" else 1e3)
    return values


def extract_and_aggregate(root: Path, output: Path) -> dict[str, np.ndarray]:
    annual = {}
    outpath = output / "spruce_daymet_era5_2015_2023_3hourly.nc"
    common_time = None
    with Dataset(outpath, "w", format="NETCDF4") as dst:
        dst.createDimension("n", 1)
        dst.createDimension("DTIME", END - START)
        dst.source = FULL_SOURCE
        dst.source_subset = str(root)
        dst.source_n_zero_based = 265563
        dst.subset_n_zero_based = 1
        dst.site = "US-SPR"
        dst.note = "Three-hour intervals; source uses 365 days/year and interval-end DTIME"
        lat = lon = None
        for name in VARIABLES:
            path = source_path(root, name)
            if not path.is_file():
                raise FileNotFoundError(path)
            with Dataset(path) as src:
                if len(src.dimensions["n"]) != 4 or len(src.dimensions["DTIME"]) != END:
                    raise ValueError(f"Unexpected Daymet–ERA5 dimensions: {path}")
                t = np.asarray(src["DTIME"][START:END], dtype=np.float64)
                if not np.allclose(t, np.arange(START, END) / 8 + 1 / 8, atol=1e-8):
                    raise ValueError(f"Unexpected interval-end time axis: {path}")
                if common_time is None:
                    common_time = t
                    lat = float(src["LATIXY"][1])
                    lon = float(src["LONGXY"][1])
                elif not np.array_equal(t, common_time):
                    raise ValueError(f"Mismatched Daymet–ERA5 time axis: {path}")
                data = np.ma.filled(src[name][1, START:END], np.nan).astype(np.float64)
                if not np.isfinite(data).all():
                    raise ValueError(f"Nonfinite {name} in Daymet–ERA5 SPRUCE cell")
                variable = dst.createVariable(name, "f4", ("n", "DTIME"), zlib=True)
                variable[0, :] = data
                variable.units = {"TBOT": "K", "QBOT": "kg kg-1", "PSRF": "Pa",
                                  "FSDS": "W m-2", "FLDS": "W m-2", "WIND": "m s-1",
                                  "PRECTmms": "kg m-2 s-1"}[name]
                by_year = data.reshape(len(YEARS), POINTS_PER_YEAR)
                annual[name] = (np.sum(by_year * 10800, axis=1)
                                if name == "PRECTmms" else
                                convert(name, np.mean(by_year, axis=1)))
        tvar = dst.createVariable("DTIME", "f8", ("DTIME",))
        tvar[:] = common_time
        tvar.units = "days since 1980-01-01 00:00:00"
        tvar.calendar = "noleap"
        for name, value, units in (("LATIXY", lat, "degrees N"),
                                   ("LONGXY", lon, "degrees E")):
            v = dst.createVariable(name, "f8", ("n",))
            v[0] = value
            v.units = units
    print(f"Extracted Daymet–ERA5 SPRUCE cell ({lat:.6f}, {lon:.6f}) to {outpath}")
    with Dataset(outpath) as ds:
        assert len(ds.dimensions["DTIME"]) == len(YEARS) * POINTS_PER_YEAR
        assert np.isclose(ds["LATIXY"][0], lat)
    return annual


def write_csv(path: Path, rows: list[dict]) -> None:
    with path.open("w", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def annual_value(versions: dict, version: str, plot: str, name: str, year: int) -> float:
    series = versions[version][plot][name]["annual"]
    if year > 2021 and version == "mip":
        return np.nan
    return float(series.loc[f"{year}-01-01"])


def bog_lake_fen_annual(archive: Path, output: Path) -> dict:
    """Aggregate US-MBP measurements; identify gap-filled FLUXNET-only fields."""
    columns = ["TIMESTAMP_START", "TA_F", "TA_F_QC", "RH", "PA", "PA_F_QC",
               "SW_IN_F", "SW_IN_F_QC", "LW_IN_F", "LW_IN_F_QC", "WS",
               "WS_F_QC", "P_F", "P_F_QC"]
    with zipfile.ZipFile(archive) as source:
        member = next(n for n in source.namelist() if "FLUXMET_HH_" in n)
        with source.open(member) as file:
            frame = pd.read_csv(file, usecols=columns)
    stamp = frame["TIMESTAMP_START"].astype(str)
    frame = frame.loc[(stamp.str[:4].astype(int).between(2015, 2023)) &
                      (stamp.str[4:8] != "0229")].copy()
    frame["year"] = frame["TIMESTAMP_START"] // 100000000
    for name in columns[1:]:
        frame.loc[frame[name] <= -9990, name] = np.nan
    # FLUXNET QC=0 denotes measured values. RH and PA are original measurements.
    measured = {
        "TBOT": frame["TA_F"].where(frame["TA_F_QC"] == 0),
        "PSRF": frame["PA"].where(frame["PA_F_QC"] == 0),
        "FSDS": frame["SW_IN_F"].where(frame["SW_IN_F_QC"] == 0),
        "FLDS": frame["LW_IN_F"].where(frame["LW_IN_F_QC"] == 0),
        "WIND": frame["WS"].where(frame["WS_F_QC"] == 0),
    }
    # Saturation vapor pressure in kPa (Magnus), using original RH and measured T/PA.
    es = 0.61094 * np.exp(17.625 * measured["TBOT"] / (measured["TBOT"] + 243.04))
    e = (frame["RH"] / 100).clip(0, 1) * es
    measured["QBOT"] = 1000 * 0.622 * e / (measured["PSRF"] - 0.378 * e)
    filled = {"FLDS": frame["LW_IN_F"], "PRECTmms": frame["P_F"]}
    result = {}
    rows = []
    for variable in VARIABLES:
        values = []
        coverage = []
        source_kind = []
        for year in YEARS:
            mask = frame["year"] == year
            observed = measured.get(variable)
            series = observed.loc[mask] if observed is not None else pd.Series(dtype=float)
            fraction = float(series.notna().mean()) if len(series) else 0.0
            if fraction >= 0.75:
                value = float(series.mean())
                kind = "measured"
            elif variable in filled:
                series = filled[variable].loc[mask]
                fraction = float(series.notna().mean())
                value = (float(series.sum()) if variable == "PRECTmms"
                         else float(series.mean())) if fraction >= 0.95 else np.nan
                kind = "gap-filled FLUXNET"
            else:
                value = np.nan
                kind = "insufficient measurement coverage"
            values.append(value)
            coverage.append(fraction)
            source_kind.append(kind)
            rows.append(dict(variable=variable, year=year, value=value,
                             coverage=fraction, source_kind=kind))
        result[variable] = dict(value=np.array(values), coverage=np.array(coverage),
                                kind=source_kind)
    write_csv(output / "bog_lake_fen_annual.csv", rows)
    return result


def make_tables(versions: dict, reference: dict, output: Path):
    ref_rows = []
    rows = []
    for variable in VARIABLES:
        unit = "mm year⁻¹" if variable == "PRECTmms" else LABELS[variable][1]
        for i, year in enumerate(YEARS):
            ref = float(reference[variable][i])
            ref_rows.append(dict(variable=variable, year=year, daymet_era5=ref, unit=unit))
            for version in VERSIONS:
                if version == "mip" and year > 2021:
                    continue
                for plot, treatment in PLOTS.items():
                    value = annual_value(versions, version, plot, variable, year)
                    rows.append(dict(variable=variable, year=year, version=version,
                                     plot=plot, treatment=treatment, forcing=value,
                                     daymet_era5=ref, difference=value-ref, unit=unit))
    write_csv(output / "daymet_era5_spruce_annual.csv", ref_rows)
    write_csv(output / "all_products_vs_daymet_era5_annual.csv", rows)
    summaries = []
    for variable in VARIABLES:
        for version in VERSIONS:
            for plot in ("07", "06"):
                subset = [r for r in rows if r["variable"] == variable
                          and r["version"] == version and r["plot"] == plot]
                delta = np.array([r["difference"] for r in subset])
                summaries.append(dict(variable=variable, version=version, plot=plot,
                                      treatment=PLOTS[plot], years=len(delta),
                                      mean_bias=float(delta.mean()),
                                      annual_rmse=float(np.sqrt(np.mean(delta**2))),
                                      unit=subset[0]["unit"]))
    write_csv(output / "ambient_product_bias_summary.csv", summaries)
    return rows


def product_plots(versions: dict, reference: dict, bog_lake: dict, output: Path) -> None:
    with PdfPages(output / "all_products_vs_daymet_era5_annual.pdf") as pdf:
        for variable in VARIABLES:
            unit = "mm year⁻¹" if variable == "PRECTmms" else LABELS[variable][1]
            fig, axes = plt.subplots(2, 2, figsize=(12, 8), constrained_layout=True)
            for col, plot in enumerate(("07", "06")):
                axes[0, col].plot(YEARS, reference[variable], color="black",
                                  linewidth=2.3, marker="o", label="Daymet–ERA5")
                fen = bog_lake[variable]
                for kind, marker, face in (("measured", "D", "#c21877"),
                                           ("gap-filled FLUXNET", "D", "white")):
                    mask = np.array([k == kind for k in fen["kind"]])
                    if mask.any():
                        label = ("Bog Lake Fen measured" if kind == "measured"
                                 else "Bog Lake Fen FLUXNET-filled")
                        axes[0, col].scatter(YEARS[mask], fen["value"][mask],
                                             marker=marker, s=52, facecolor=face,
                                             edgecolor="#c21877", linewidth=1.5,
                                             zorder=10, label=label)
                        axes[1, col].scatter(YEARS[mask],
                                             (fen["value"]-reference[variable])[mask],
                                             marker=marker, s=52, facecolor=face,
                                             edgecolor="#c21877", linewidth=1.5,
                                             zorder=10)
                axes[1, col].axhline(0, color="black", linewidth=1)
                for version in VERSIONS:
                    years = YEARS[:7] if version == "mip" else YEARS
                    vals = np.array([annual_value(versions, version, plot, variable, y)
                                     for y in years])
                    style = dict(color=COLORS[version], linewidth=1.6,
                                 marker="o", markersize=3, label=VERSION_LABELS[version])
                    axes[0, col].plot(years, vals, **style)
                    axes[1, col].plot(years, vals-reference[variable][:len(years)], **style)
                axes[0, col].set_title(f"{PLOTS[plot]} annual value")
                axes[1, col].set_title(f"{PLOTS[plot]} minus Daymet–ERA5")
                axes[0, col].set_ylabel(unit)
                axes[1, col].set_ylabel(unit)
                axes[1, col].set_xlabel("Year")
                for row in (0, 1):
                    axes[row, col].grid(True, color="0.88", linewidth=0.6)
                    axes[row, col].set_xticks(YEARS)
                    axes[row, col].tick_params(axis="x", rotation=45)
                if variable == "PRECTmms":
                    axes[0, col].set_yscale("log")
                    axes[1, col].set_yscale("symlog", linthresh=100)
            fig.suptitle(f"{LABELS[variable][0]}: SPRUCE, Daymet–ERA5, Bog Lake Fen",
                         fontsize=14)
            fig.legend(*axes[0, 0].get_legend_handles_labels(),
                       loc="outside lower center", ncol=3, fontsize=8)
            pdf.savefig(fig)
            if variable in ("TBOT", "PRECTmms", "FSDS"):
                fig.savefig(output / f"products_vs_daymet_{variable}.png", dpi=160)
            plt.close(fig)


def treatment_heatmaps(rows: list[dict], reference: dict, bog_lake: dict, output: Path) -> None:
    with PdfPages(output / "all_treatments_and_products_bias_heatmaps.pdf") as pdf:
        for variable in VARIABLES:
            matrices = {}
            for version in VERSIONS:
                matrix = np.full((len(PLOTS), len(YEARS)), np.nan)
                for i, plot in enumerate(PLOTS):
                    for j, year in enumerate(YEARS):
                        if version == "mip" and year > 2021:
                            continue
                        record = next(r for r in rows if r["variable"] == variable
                                      and r["version"] == version and r["plot"] == plot
                                      and r["year"] == year)
                        matrix[i, j] = record["difference"]
                matrices[version] = matrix
            all_abs = np.concatenate([np.abs(m[np.isfinite(m)]) for m in matrices.values()])
            vmax = float(np.percentile(all_abs, 95))
            vmax = max(vmax, 1e-6)
            actual_max = float(np.max(all_abs))
            cmap = plt.cm.RdBu_r.copy()
            cmap.set_bad("#dddddd")
            fig, axes = plt.subplots(3, 2, figsize=(14, 11), constrained_layout=True)
            for ax, version in zip(axes.flat, VERSIONS):
                image = ax.imshow(matrices[version], aspect="auto", cmap=cmap,
                                  norm=TwoSlopeNorm(vmin=-vmax, vcenter=0, vmax=vmax))
                ax.set_title(VERSION_LABELS[version])
                ax.set_xticks(range(len(YEARS)), labels=YEARS, rotation=45)
                ax.set_yticks(range(len(PLOTS)), labels=PLOTS.values(), fontsize=8)
            last = axes.flat[-1]
            last.plot(YEARS, reference[variable], color="black", marker="o")
            fen = bog_lake[variable]
            for kind, face in (("measured", "#c21877"),
                               ("gap-filled FLUXNET", "white")):
                mask = np.array([k == kind for k in fen["kind"]])
                if mask.any():
                    last.scatter(YEARS[mask], fen["value"][mask], marker="D", s=45,
                                 facecolor=face, edgecolor="#c21877", zorder=10,
                                 label=("US-MBP measured" if kind == "measured"
                                        else "US-MBP filled"))
            last.legend(fontsize=7)
            last.set_xticks(YEARS, labels=YEARS, rotation=45)
            last.grid(True, color="0.88", linewidth=0.6)
            last.set_title("Daymet–ERA5 and Bog Lake Fen")
            last.set_ylabel("mm year⁻¹" if variable == "PRECTmms" else LABELS[variable][1])
            unit = "mm year⁻¹" if variable == "PRECTmms" else LABELS[variable][1]
            fig.colorbar(image, ax=list(axes.flat[:5]), shrink=0.68,
                         label=f"SPRUCE − Daymet–ERA5 ({unit}); colors clipped at ±{vmax:.2g}; max |Δ|={actual_max:.2g}")
            fig.suptitle(f"Annual {LABELS[variable][0]} difference for every SPRUCE plot, 2015–2023")
            pdf.savefig(fig)
            if variable == "PRECTmms":
                fig.savefig(output / "all_products_precipitation_bias_heatmaps.png", dpi=145)
            plt.close(fig)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--spruce-root", type=Path,
                        default=Path("/Users/zdr/models/inputdata/SPRUCE_data"))
    parser.add_argument("--daymet-subset", type=Path, default=ROOT)
    parser.add_argument("--bog-lake-archive", type=Path, default=BOG_LAKE_ARCHIVE)
    parser.add_argument("--output", type=Path,
                        default=Path("/Users/zdr/models/output/spruce_forcing_vs_daymet_era5_20261113"))
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    reference = extract_and_aggregate(args.daymet_subset, args.output)
    bog_lake = bog_lake_fen_annual(args.bog_lake_archive, args.output)
    versions = read_versions(args.spruce_root)
    rows = make_tables(versions, reference, args.output)
    product_plots(versions, reference, bog_lake, args.output)
    treatment_heatmaps(rows, reference, bog_lake, args.output)
    (args.output / "README.md").write_text(
        "# SPRUCE forcing versus Daymet–ERA5 TESSFA1\n\n"
        "Reference: the US-SPR row (zero-based subset row 1) of the local "
        "`cpl_bypass_5sites` copy, originally extracted from zero-based full "
        "grid index 265563 in `" + FULL_SOURCE + "`. The reference cell is "
        "47.583333°N, 93.458333°W; the SPRUCE plot forcing is tagged "
        "47.563°N, 93.488°W. The extracted 2015–2023 three-hour data are "
        "in `spruce_daymet_era5_2015_2023_3hourly.nc`.\n\n"
        "The seven directly comparable fields are TBOT, QBOT, PSRF, FSDS, "
        "FLDS, WIND, and PRECTmms. Daymet–ERA5 TESSFA1 provides no direct "
        "reference for RH, VPD, PAR, CO2, ZBOT, soil temperature, water-table "
        "depth, or snow depth; those fields are intentionally omitted rather "
        "than compared to an unlabelled proxy.\n\n"
        "All annual temperature, humidity, pressure, radiation, and wind "
        "values are time means; precipitation is a yearly sum of interval "
        "water equivalent. The regional file uses three-hour interval-end "
        "timestamps and 365-day years; SPRUCE uses 30-minute records on "
        "the same annual no-leap grouping. MIP ends in 2021; all later "
        "SPRUCE products end in 2023. Warming treatments are intentionally "
        "warmer than the untreated regional reference.\n\n"
        "`all_products_vs_daymet_era5_annual.pdf` compares all five SPRUCE "
        "versions for TAMB and T0. `all_treatments_and_products_bias_heatmaps.pdf` "
        "shows every treatment and product. CSVs give all annual values and "
        "differences. The T9 eCO2 precipitation outliers in older products "
        "are color-clipped in heatmaps; actual maximum differences are "
        "reported on each colorbar.\n\n"
        "Bog Lake Fen overlay: AmeriFlux FLUXNET-1F US-MBP v1.3_r1, "
        "https://doi.org/10.17190/AMF/3027340 (local source: `" + str(args.bog_lake_archive) + "`). "
        "Filled magenta diamonds use measured values (at least 75% annual "
        "half-hour coverage). Open magenta diamonds use FLUXNET gap-filled "
        "values; precipitation has no raw measurements in 2015–2023, and "
        "longwave has no measured coverage before 2022. QBOT is calculated "
        "from measured RH, air temperature, and pressure. Leap days are "
        "removed from US-MBP. US-MBP is a nearby fen, not a collocated "
        "SPRUCE enclosure. Source type and coverage by year are in "
        "`bog_lake_fen_annual.csv`. The US-MBP FLUXNET precipitation values "
        "are entirely ERA-downscaled and total roughly 1,900–3,200 mm/year, "
        "far above the other products here. They are shown as a flagged data "
        "product, not a precipitation benchmark.\n",
        encoding="utf-8")
    print(f"Wrote comparison to {args.output}")


if __name__ == "__main__":
    main()
