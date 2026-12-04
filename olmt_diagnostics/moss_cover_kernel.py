#!/usr/bin/env python3
"""Offline moss-cover redistribution diagnostic for SPRUCE.

The diagnostic holds mature moss leaf carbon/LAI fixed, redistributes that
leaf area over candidate cover fractions, and replays hourly photosynthesis
using radiation already computed by ELM.  It never modifies an ELM state or
flux and therefore cannot affect carbon, water, or energy conservation.

Two radiation assumptions are reported:

* ``transmitted``: moss sees the topounit-mean lower-surface radiation.  The
  existing moss patch contributes its pre-moss absorbed solar radiation and
  vascular patches contribute SABG (radiation transmitted through the canopy
  and absorbed by the ground).
* ``open``: every redistributed moss patch retains the radiation of the
  existing open moss patch.  This is an intentionally optimistic upper bound
  that isolates the benefit of reducing moss self-shading.

Hourly light-use efficiency and the effective extinction coefficient are
diagnosed from the active moss patch.  Absolute GPP is anchored to a mature
PFT-level history average supplied with --mature-history; the offline hourly
kernel determines only the cover-fraction response ratios.
"""

from __future__ import annotations

import argparse
import csv
from pathlib import Path

import matplotlib.pyplot as plt
import netCDF4
import numpy as np


SECONDS_PER_YEAR = 365.0 * 86400.0
MOSS_PFT = 18
COVERS = np.array([0.25, 0.50, 0.75, 1.00])


def _array(dataset, name, pft):
    return np.ma.filled(dataset.variables[name][:, pft], np.nan).astype(float)


def _active_pft(dataset, topounit, pft_type):
    topo = dataset.variables["pfts1d_topounit"][:]
    pft = dataset.variables["pfts1d_itype_veg"][:]
    active = dataset.variables["pfts1d_active"][:]
    hits = np.where((topo == topounit) & (pft == pft_type) & (active == 1))[0]
    if hits.size != 1:
        raise RuntimeError(
            f"Expected one active PFT {pft_type} in topounit {topounit}; "
            f"found {hits.tolist()}"
        )
    return int(hits[0])


def _topounit_metadata(surface):
    is_bog = np.asarray(surface.variables["TopounitIsBog"][:, 0]) == 1
    elevation = np.asarray(surface.variables["TopounitAveElv"][:, 0], dtype=float)
    area = np.asarray(surface.variables["TopounitFracArea"][:, 0], dtype=float)
    bog = np.where(is_bog)[0]
    if bog.size != 2:
        raise RuntimeError(f"Expected two SPRUCE bog topounits; found {bog.size}")
    bog = bog[np.argsort(elevation[bog])]
    return {
        "hollow": {"zero_index": int(bog[0]), "area": float(area[bog[0]])},
        "hummock": {"zero_index": int(bog[1]), "area": float(area[bog[1]])},
    }


def _kernel_for_topounit(hourly, mature, meta, label):
    topounit = meta["zero_index"] + 1  # history metadata is one-based
    moss = _active_pft(hourly, topounit, MOSS_PFT)
    weights = np.asarray(hourly.variables["pfts1d_wttopounit"][:], dtype=float)
    topo = np.asarray(hourly.variables["pfts1d_topounit"][:])
    active = np.asarray(hourly.variables["pfts1d_active"][:]) == 1
    pft_type = np.asarray(hourly.variables["pfts1d_itype_veg"][:])

    moss_cover = float(weights[moss])
    if not np.isclose(moss_cover, 0.25, atol=1.0e-5):
        raise RuntimeError(f"Expected current moss cover 0.25, found {moss_cover}")

    mature_lai = float(mature.variables["TLAI"][0, moss])
    mature_leafc = float(mature.variables["LEAFC"][0, moss])
    mature_patch_gpp = float(mature.variables["GPP"][0, moss]) * SECONDS_PER_YEAR
    mature_plot_gpp = moss_cover * mature_patch_gpp

    current_lai = _array(hourly, "TLAI", moss)
    fsa = _array(hourly, "FSA", moss)
    sabv = _array(hourly, "SABV", moss)
    fpsn = _array(hourly, "FPSN", moss)

    # Effective extinction coefficient.  FSA = SABV + SABG to roundoff, so
    # SABV/FSA is the fraction of absorbed surface radiation intercepted by
    # the current moss canopy.
    valid_k = (fsa > 5.0) & (sabv > 0.0) & (current_lai > 0.05)
    k = np.full(fsa.shape, np.nan)
    intercepted = np.clip(sabv[valid_k] / fsa[valid_k], 1.0e-6, 0.999999)
    k[valid_k] = -np.log1p(-intercepted) / current_lai[valid_k]
    median_k = float(np.nanmedian(k))
    k[~np.isfinite(k)] = median_k
    k = np.clip(k, 0.05, 2.0)

    # Preserve the modeled hourly physiological response.  The ratio includes
    # temperature, water, and nutrient constraints represented by the mature
    # run, while the virtual canopy changes only absorbed radiation geometry.
    lue = np.zeros(fsa.shape, dtype=float)
    valid_lue = (sabv > 1.0) & (fpsn > 0.0)
    lue[valid_lue] = fpsn[valid_lue] / sabv[valid_lue]
    if np.any(valid_lue):
        lue = np.clip(lue, 0.0, np.nanpercentile(lue[valid_lue], 99.5))

    # Radiation available to a uniformly distributed lower-surface moss
    # layer.  The existing exclusive moss patch supplies its pre-moss FSA;
    # all other active vegetated patches supply their transmitted SABG.
    transmitted = moss_cover * fsa
    host_mask = (
        (topo == topounit)
        & active
        & (weights > 0.0)
        & (pft_type != MOSS_PFT)
    )
    host_indices = np.where(host_mask)[0]
    for host in host_indices:
        transmitted += weights[host] * _array(hourly, "SABG", int(host))

    def integral(cover, radiation):
        local_lai = mature_lai * moss_cover / cover
        absorbed = radiation * (1.0 - np.exp(-k * local_lai))
        return float(np.nansum(cover * lue * absorbed))

    open_baseline = integral(moss_cover, fsa)
    if open_baseline <= 0.0:
        raise RuntimeError(f"Non-positive open-canopy kernel for {label}")

    rows = []
    for cover in COVERS:
        open_ratio = integral(float(cover), fsa) / open_baseline
        transmitted_ratio = integral(float(cover), transmitted) / open_baseline
        rows.append(
            {
                "topounit": label,
                "cover_fraction": float(cover),
                "local_lai": mature_lai * moss_cover / float(cover),
                "mature_leafc_gC_m2_patch": mature_leafc,
                "mature_baseline_gpp_gC_m2_yr": mature_plot_gpp,
                "gpp_transmitted_gC_m2_yr": mature_plot_gpp * transmitted_ratio,
                "gpp_open_upper_gC_m2_yr": mature_plot_gpp * open_ratio,
                "transmitted_ratio_to_baseline": transmitted_ratio,
                "open_ratio_to_baseline": open_ratio,
                "median_extinction_coefficient": median_k,
                "mean_available_to_open_radiation_ratio": float(
                    np.nansum(lue * transmitted) / np.nansum(lue * fsa)
                ),
            }
        )
    return rows


def _weighted_rows(results, metadata):
    total_area = sum(metadata[name]["area"] for name in ("hollow", "hummock"))
    rows = []
    for cover in COVERS:
        selected = {
            name: next(
                row
                for row in results[name]
                if np.isclose(row["cover_fraction"], cover)
            )
            for name in ("hollow", "hummock")
        }
        row = {"topounit": "bog_weighted", "cover_fraction": float(cover)}
        for key in (
            "local_lai",
            "mature_leafc_gC_m2_patch",
            "mature_baseline_gpp_gC_m2_yr",
            "gpp_transmitted_gC_m2_yr",
            "gpp_open_upper_gC_m2_yr",
            "transmitted_ratio_to_baseline",
            "open_ratio_to_baseline",
            "median_extinction_coefficient",
            "mean_available_to_open_radiation_ratio",
        ):
            row[key] = sum(
                metadata[name]["area"] * selected[name][key]
                for name in ("hollow", "hummock")
            ) / total_area
        rows.append(row)
    return rows


def _write_csv(path, results, weighted):
    rows = results["hollow"] + results["hummock"] + weighted
    with path.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def _plot(path, results, weighted):
    fig, axes = plt.subplots(1, 3, figsize=(13.2, 4.2))
    colors = {"hollow": "#2b83ba", "hummock": "#d7191c"}

    for name in ("hollow", "hummock"):
        rows = results[name]
        cover = [row["cover_fraction"] for row in rows]
        axes[0].plot(
            cover,
            [row["local_lai"] for row in rows],
            marker="o",
            color=colors[name],
            label=name.capitalize(),
        )
        axes[2].plot(
            cover,
            [row["gpp_transmitted_gC_m2_yr"] for row in rows],
            marker="o",
            color=colors[name],
            label=name.capitalize(),
        )
        axes[2].axhline(
            rows[0]["mature_baseline_gpp_gC_m2_yr"],
            color=colors[name],
            linestyle=":",
            linewidth=1.2,
        )

    cover = [row["cover_fraction"] for row in weighted]
    axes[1].plot(
        cover,
        [row["gpp_transmitted_gC_m2_yr"] for row in weighted],
        marker="o",
        linewidth=2.2,
        color="#1b7837",
        label="Transmitted radiation",
    )
    axes[1].plot(
        cover,
        [row["gpp_open_upper_gC_m2_yr"] for row in weighted],
        marker="s",
        linestyle="--",
        linewidth=1.8,
        color="#762a83",
        label="Open-radiation upper bound",
    )
    baseline = weighted[0]["mature_baseline_gpp_gC_m2_yr"]
    axes[1].axhline(
        baseline,
        color="black",
        linestyle=":",
        linewidth=1.3,
        label="Current exclusive-patch GPP",
    )

    axes[0].set_title("Fixed leaf carbon changes local LAI")
    axes[0].set_ylabel("Local moss LAI")
    axes[0].legend(frameon=False)
    axes[1].set_title("Hollow–hummock weighted response")
    axes[1].set_ylabel(r"Moss GPP (g C m$^{-2}$ yr$^{-1}$)")
    axes[1].legend(frameon=False, fontsize=8)
    axes[2].set_title("Transmitted-radiation response by topounit")
    axes[2].set_ylabel(r"Moss GPP (g C m$^{-2}$ yr$^{-1}$)")
    axes[2].legend(frameon=False)
    for axis in axes:
        axis.set_xlabel("Moss cover fraction")
        axis.set_xticks(COVERS)
        axis.grid(alpha=0.22)
    fig.suptitle("Diagnostic-only moss cover redistribution (mature member 370)")
    fig.tight_layout()
    fig.savefig(path, dpi=180, bbox_inches="tight")
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--hourly", required=True, help="One complete hourly ELM PFT history file")
    parser.add_argument("--mature-history", required=True, help="Mature PFT-level mean history file")
    parser.add_argument("--surface", required=True, help="Surface dataset used by the hourly run")
    parser.add_argument("--output-dir", required=True)
    args = parser.parse_args()

    output = Path(args.output_dir)
    output.mkdir(parents=True, exist_ok=True)
    with netCDF4.Dataset(args.hourly) as hourly, netCDF4.Dataset(
        args.mature_history
    ) as mature, netCDF4.Dataset(args.surface) as surface:
        metadata = _topounit_metadata(surface)
        results = {
            name: _kernel_for_topounit(hourly, mature, meta, name)
            for name, meta in metadata.items()
        }
    weighted = _weighted_rows(results, metadata)
    csv_path = output / "moss_cover_kernel_results.csv"
    png_path = output / "moss_cover_kernel_results.png"
    _write_csv(csv_path, results, weighted)
    _plot(png_path, results, weighted)

    print(f"Wrote {csv_path}")
    print(f"Wrote {png_path}")
    print("\nBog-weighted diagnostic:")
    for row in weighted:
        print(
            f"  cover={row['cover_fraction']:.2f}  "
            f"LAI={row['local_lai']:.2f}  "
            f"GPP(transmitted)={row['gpp_transmitted_gC_m2_yr']:.1f}  "
            f"GPP(open upper)={row['gpp_open_upper_gC_m2_yr']:.1f}"
        )


if __name__ == "__main__":
    main()
