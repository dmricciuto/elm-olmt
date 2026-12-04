#!/usr/bin/env python3
"""Audit paired-bog shortwave partitioning against its disabled control."""

from __future__ import annotations

import argparse
from pathlib import Path

import netCDF4
import numpy as np


def values(dataset: netCDF4.Dataset, name: str) -> np.ndarray:
    return np.ma.filled(dataset.variables[name][:], np.nan).astype(float)


def weighted_patch_mean(
    data: np.ndarray, topounit: np.ndarray, weights: np.ndarray, index: int
) -> np.ndarray:
    mask = (topounit == index) & np.isfinite(weights) & (weights > 0.0)
    selected_weights = weights[mask]
    return np.nansum(data[:, mask] * selected_weights[None, :], axis=1) / np.sum(
        selected_weights
    )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("baseline", type=Path)
    parser.add_argument("multicanopy", type=Path)
    parser.add_argument("--previous-baseline", type=Path)
    args = parser.parse_args()

    with netCDF4.Dataset(args.baseline) as base, netCDF4.Dataset(
        args.multicanopy
    ) as multi:
        pft_topounit = values(multi, "pfts1d_topounit").astype(int)
        pft_type = values(multi, "pfts1d_itype_veg").astype(int)
        pft_weight = values(multi, "pfts1d_wttopounit")
        column_topounit = values(multi, "cols1d_topounit").astype(int)
        topounits = sorted(set(pft_topounit[np.isfinite(pft_weight)]))
        fen_topounit = topounits[0]
        paired_topounits = topounits[1:3]

        print("Topounit patch composition (PFT type: topounit weight)")
        for topounit in topounits:
            mask = (pft_topounit == topounit) & (pft_weight > 0.0)
            entries = ", ".join(
                f"{kind}:{weight:.6f}"
                for kind, weight in zip(pft_type[mask], pft_weight[mask])
            )
            print(f"  {topounit}: {entries}")

        paired = np.isin(pft_topounit, paired_topounits) & (pft_weight > 0.0)
        fen = (pft_topounit == fen_topounit) & (pft_weight > 0.0)
        closure = values(multi, "MC_SW_CLOSURE")
        print(
            "Maximum |MC_SW_CLOSURE| over paired-bog patches: "
            f"{np.nanmax(np.abs(closure[:, paired])):.6e} W m-2"
        )
        print(
            "Maximum multicanopy diagnostic magnitude on fen: "
            f"{max(np.nanmax(np.abs(values(multi, name)[:, fen])) for name in ['MC_TREE_ABS_SW', 'MC_UNDERSTORY_ABS_SW', 'MC_LOWER_ABS_SW']):.6e} W m-2"
        )

        moss_par = values(multi, "MOSS_UNDERSTORY_PAR")
        lower_par = values(multi, "MC_LOWER_PAR_DIRECT") + values(
            multi, "MC_LOWER_PAR_DIFFUSE"
        )
        mismatch = np.abs(moss_par[:, paired] - lower_par[:, paired])
        exposed_moss = moss_par[:, paired] > 1.e-12
        print(
            "Maximum |moss PAR - layered lower PAR| while moss is exposed: "
            f"{np.nanmax(mismatch[exposed_moss]):.6e} W m-2"
        )
        snow_free_season = mismatch[120:300, :]
        print(
            "Maximum |moss PAR - layered lower PAR| during days 121-300: "
            f"{np.nanmax(snow_free_season):.6e} W m-2"
        )
        print(
            "Snow-filtered patch-days with zero exposed-moss PAR and positive "
            f"lower-surface PAR: {np.count_nonzero((moss_par[:, paired] <= 1.e-12) & (lower_par[:, paired] > 1.e-12))}"
        )
        mismatch_time, mismatch_patch_local = np.unravel_index(
            np.nanargmax(mismatch), mismatch.shape
        )
        mismatch_patch = np.flatnonzero(paired)[mismatch_patch_local]
        print(
            "  maximum at time index "
            f"{mismatch_time}, patch {mismatch_patch}, "
            f"MOSS_UNDERSTORY_PAR={moss_par[mismatch_time, mismatch_patch]:.6f}, "
            f"MC_LOWER_PAR={lower_par[mismatch_time, mismatch_patch]:.6f}"
        )
        for patch in np.flatnonzero(paired):
            nonzero_moss = np.count_nonzero(np.abs(moss_par[:, patch]) > 1.e-12)
            nonzero_lower = np.count_nonzero(np.abs(lower_par[:, patch]) > 1.e-12)
            print(
                f"  patch {patch} (topounit {pft_topounit[patch]}, "
                f"PFT {pft_type[patch]}): nonzero moss/lower days "
                f"{nonzero_moss}/{nonzero_lower}"
            )

        print("Annual-mean paired-bog shortwave partition (W m-2)")
        for topounit in paired_topounits:
            terms = {}
            for name in [
                "MC_TREE_ABS_SW",
                "MC_UNDERSTORY_ABS_SW",
                "MC_LOWER_ABS_SW",
                "FSR",
            ]:
                terms[name] = np.nanmean(
                    weighted_patch_mean(
                        values(multi, name), pft_topounit, pft_weight, topounit
                    )
                )
            print(
                f"  topounit {topounit}: "
                + ", ".join(f"{name}={value:.4f}" for name, value in terms.items())
            )

        base_tsoi = values(base, "TSOI")[:, 0, :]
        multi_tsoi = values(multi, "TSOI")[:, 0, :]
        print("First-layer soil-temperature response, multicanopy - baseline (K)")
        for topounit in sorted(set(column_topounit)):
            mask = column_topounit == topounit
            difference = multi_tsoi[:, mask] - base_tsoi[:, mask]
            print(
                f"  topounit {topounit}: mean={np.nanmean(difference):.6f}, "
                f"max_abs={np.nanmax(np.abs(difference)):.6f}"
            )

        if args.previous_baseline is not None:
            differing = []
            with netCDF4.Dataset(args.previous_baseline) as previous:
                for name in sorted(set(previous.variables) & set(base.variables)):
                    old = previous.variables[name]
                    new = base.variables[name]
                    if old.shape != new.shape or old.dtype.kind not in "biufc":
                        continue
                    old_values = np.ma.filled(old[:], np.nan)
                    new_values = np.ma.filled(new[:], np.nan)
                    if not np.array_equal(old_values, new_values, equal_nan=True):
                        differing.append(name)
            print(
                "Switch-off baseline BFB against previous executable: "
                + ("PASS" if not differing else f"FAIL ({', '.join(differing)})")
            )


if __name__ == "__main__":
    main()
