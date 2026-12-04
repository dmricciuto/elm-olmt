#!/usr/bin/env python3
"""Add winter leaf retention to a prescribed SPRUCE peatland-shrub LAI stream."""

import argparse
from pathlib import Path
import shutil

import numpy as np
from netCDF4 import Dataset


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--winter-lai", type=float, default=1.5)
    parser.add_argument("--peak-lai", type=float, default=3.0)
    args = parser.parse_args()
    if not 0 <= args.winter_lai < args.peak_lai:
        parser.error("Require 0 <= winter-lai < peak-lai")
    if args.source.resolve() == args.output.resolve() or args.output.exists():
        parser.error("Output must be a new file so the source experiment remains reproducible")

    args.output.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(args.source, args.output)
    with Dataset(args.output, "a") as ds:
        shrub = ds.variables["LAI_14"]
        old = np.ma.filled(shrub[:], np.nan).astype(float)
        if not np.isfinite(old).all() or np.nanmin(old) < 0 or np.nanmax(old) <= 0:
            raise ValueError("Source PFT14 LAI must be finite, nonnegative, and seasonal")
        # Preserve the source phenology while retaining half of the peak leaf
        # area through winter. Other PFTs and the moss understory are untouched.
        shrub[:] = args.winter_lai + (args.peak_lai - args.winter_lai) * old / old.max()
        ds.setncattr("peatland_shrub_leaf_retention_note",
                     f"PFT14 seasonal LAI from {args.source.name}; minimum "
                     f"{args.winter_lai:g}, maximum {args.peak_lai:g}. "
                     "PFT3, PFT5, and moss LAI unchanged.")
    with Dataset(args.output) as ds:
        values = np.asarray(ds.variables["LAI_14"][:12, 0, 0])
        if not np.isclose(values.min(), args.winter_lai) or not np.isclose(values.max(), args.peak_lai):
            raise RuntimeError("Generated PFT14 LAI does not meet the requested bounds")
        print(f"PFT14 monthly LAI: {np.round(values, 3)}")
        print(args.output)


if __name__ == "__main__":
    main()
