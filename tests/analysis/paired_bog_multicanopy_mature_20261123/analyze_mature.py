#!/usr/bin/env python3
"""Compare the mature-restart paired-bog multicanopy test with its control."""

from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib.pyplot as plt
import netCDF4
import numpy as np


SECONDS_PER_DAY = 86400.0


def values(dataset: netCDF4.Dataset, name: str) -> np.ndarray:
    return np.ma.filled(dataset.variables[name][:], np.nan).astype(float)


def weighted_mean(data: np.ndarray, mask: np.ndarray, weights: np.ndarray) -> np.ndarray:
    selected = weights[mask]
    return np.nansum(data[..., mask] * selected, axis=-1) / np.sum(selected)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("baseline", type=Path)
    parser.add_argument("multicanopy", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)

    with netCDF4.Dataset(args.baseline) as baseline, netCDF4.Dataset(
        args.multicanopy
    ) as multicanopy:
        pft_topounit = values(multicanopy, "pfts1d_topounit").astype(int)
        pft_type = values(multicanopy, "pfts1d_itype_veg").astype(int)
        pft_weight = values(multicanopy, "pfts1d_wttopounit")
        column_topounit = values(multicanopy, "cols1d_topounit").astype(int)
        column_weight = values(multicanopy, "cols1d_wttopounit")
        days = np.arange(1, len(multicanopy.dimensions["time"]) + 1)
        labels = {2: "Hollow", 3: "Hummock"}

        paired = np.isin(pft_topounit, list(labels)) & (pft_weight > 0.0)
        fen = (pft_topounit == 1) & (pft_weight > 0.0)
        closure = values(multicanopy, "MC_SW_CLOSURE")
        max_closure = np.nanmax(np.abs(closure[:, paired]))
        fen_diagnostic = max(
            np.nanmax(np.abs(values(multicanopy, name)[:, fen]))
            for name in [
                "MC_TREE_ABS_SW",
                "MC_UNDERSTORY_ABS_SW",
                "MC_LOWER_ABS_SW",
            ]
        )

        figure, axes = plt.subplots(3, 2, figsize=(13, 10), sharex=True)
        colors = {
            "MC_TREE_ABS_SW": "#35618d",
            "MC_UNDERSTORY_ABS_SW": "#5e9c76",
            "MC_LOWER_ABS_SW": "#c99645",
            "FSR": "#777777",
        }
        names = {
            "MC_TREE_ABS_SW": "tree absorption",
            "MC_UNDERSTORY_ABS_SW": "understory absorption",
            "MC_LOWER_ABS_SW": "lower-surface absorption",
            "FSR": "reflection",
        }

        summary_lines = [
            "# Mature paired-bog multicanopy comparison",
            "",
            f"- Maximum paired-topounit shortwave residual: {max_closure:.3e} W m-2.",
            f"- Maximum multicanopy diagnostic on the fen: {fen_diagnostic:.3e} W m-2.",
            "- Both cases use the same mature LOWMOSS member-140 restart, parameter file, forcing, and one-year 2015 period.",
            "",
        ]

        for column, topounit in enumerate(labels):
            pft_mask = (pft_topounit == topounit) & (pft_weight > 0.0)
            col_mask = (column_topounit == topounit) & (column_weight > 0.0)

            ax = axes[0, column]
            for name in colors:
                series = weighted_mean(
                    values(multicanopy, name), pft_mask, pft_weight
                )
                ax.plot(days, series, color=colors[name], lw=1.2, label=names[name])
            ax.set_title(f"{labels[topounit]} shortwave partition")
            ax.set_ylabel("W m$^{-2}$")
            ax.grid(alpha=0.2)
            ax.legend(loc="upper left", fontsize=8, frameon=False)

            base_tsoi = weighted_mean(
                values(baseline, "TSOI")[:, 0, :], col_mask, column_weight
            )
            multi_tsoi = weighted_mean(
                values(multicanopy, "TSOI")[:, 0, :], col_mask, column_weight
            )
            ax = axes[1, column]
            ax.plot(days, base_tsoi - 273.15, color="black", lw=1.1, label="control")
            ax.plot(
                days,
                multi_tsoi - 273.15,
                color="#bd3b34",
                lw=1.1,
                label="multicanopy",
            )
            ax.set_title(f"{labels[topounit]} first-layer soil temperature")
            ax.set_ylabel("°C")
            ax.grid(alpha=0.2)

            base_fpsn = weighted_mean(
                values(baseline, "MOSS_UNDERSTORY_FPSN"), pft_mask, pft_weight
            )
            multi_fpsn = weighted_mean(
                values(multicanopy, "MOSS_UNDERSTORY_FPSN"),
                pft_mask,
                pft_weight,
            )
            ax = axes[2, column]
            ax.plot(days, base_fpsn, color="black", lw=1.1, label="control")
            ax.plot(days, multi_fpsn, color="#2f7f55", lw=1.1, label="multicanopy")
            ax.set_title(f"{labels[topounit]} moss photosynthesis")
            ax.set_ylabel("µmol CO$_2$ m$^{-2}$ s$^{-1}$")
            ax.set_xlabel("Day of 2015")
            ax.grid(alpha=0.2)

            tsoi_difference = multi_tsoi - base_tsoi
            base_moss_carbon = np.nansum(base_fpsn) * SECONDS_PER_DAY / 1.0e6
            multi_moss_carbon = np.nansum(multi_fpsn) * SECONDS_PER_DAY / 1.0e6
            summary_lines.extend(
                [
                    f"## {labels[topounit]}",
                    "",
                    f"- First-layer TSOI response: mean {np.nanmean(tsoi_difference):+.3f} K; maximum absolute {np.nanmax(np.abs(tsoi_difference)):.3f} K.",
                    f"- Integrated moss FPSN: control {base_moss_carbon:.2f}, multicanopy {multi_moss_carbon:.2f} mol CO2 m-2 yr-1 ({100.0 * (multi_moss_carbon / base_moss_carbon - 1.0):+.1f}%).",
                ]
            )

            for flux_name, label in [
                ("QFLX_MOSS_EVAP", "moss evaporation"),
                ("QVEGT", "vegetation evapotranspiration"),
                ("QSOIL", "soil evaporation"),
            ]:
                base_flux = weighted_mean(
                    values(baseline, flux_name), pft_mask, pft_weight
                )
                multi_flux = weighted_mean(
                    values(multicanopy, flux_name), pft_mask, pft_weight
                )
                base_total = np.nansum(base_flux) * SECONDS_PER_DAY
                multi_total = np.nansum(multi_flux) * SECONDS_PER_DAY
                summary_lines.append(
                    f"- Annual {label}: control {base_total:.2f}, multicanopy {multi_total:.2f} mm ({multi_total-base_total:+.2f} mm)."
                )

            summary_lines.append("")
            for kind, label in [(3, "evergreen tree"), (5, "deciduous tree"), (14, "shrub")]:
                kind_mask = pft_mask & (pft_type == kind)
                if not np.any(kind_mask):
                    continue
                entry = int(np.flatnonzero(kind_mask)[0])
                base_npp = np.nansum(values(baseline, "NPP")[:, entry]) * SECONDS_PER_DAY
                multi_npp = (
                    np.nansum(values(multicanopy, "NPP")[:, entry]) * SECONDS_PER_DAY
                )
                base_lai = np.nanmean(values(baseline, "TLAI")[:, entry])
                multi_lai = np.nanmean(values(multicanopy, "TLAI")[:, entry])
                summary_lines.append(
                    f"- {label}: NPP {base_npp:.1f} → {multi_npp:.1f} g C m-2 yr-1; mean TLAI {base_lai:.2f} → {multi_lai:.2f}."
                )
            summary_lines.append("")

        handles, legend_labels = axes[1, 0].get_legend_handles_labels()
        axes[1, 0].legend(handles, legend_labels, loc="best", frameon=False)
        axes[2, 0].legend(loc="best", frameon=False)
        figure.suptitle(
            "SPRUCE mature-restart paired-bog multicanopy test (2015)", y=0.995
        )
        figure.tight_layout(rect=(0, 0, 1, 0.975))
        figure.savefig(args.output / "mature_multicanopy_comparison.png", dpi=180)
        plt.close(figure)

        (args.output / "summary.md").write_text("\n".join(summary_lines) + "\n")


if __name__ == "__main__":
    main()
