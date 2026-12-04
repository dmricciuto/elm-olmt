"""Seed a moss-covered SPRUCE fen from an existing bog moss restart patch.

This is an experiment-specific restart transform, not a general PFT remapper.
It preserves column/soil state and all other PFTs, and never edits the source.
"""

import argparse
import os
import shutil

import netCDF4
import numpy as np


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source")
    parser.add_argument("output")
    args = parser.parse_args()

    source = os.path.realpath(args.source)
    output = os.path.realpath(args.output)
    if source == output or os.path.exists(output):
        raise ValueError("Output must be a new path, separate from the source")

    with netCDF4.Dataset(source) as src:
        top = np.asarray(src.variables["pfts1d_topounit_index"][:])
        veg = np.asarray(src.variables["pfts1d_itypveg"][:])
        col = np.asarray(src.variables["pfts1d_column_index"][:])
        def index(t, v, c):
            matches = np.flatnonzero((top == t) & (veg == v) & (col == c))
            if len(matches) != 1:
                raise ValueError(f"Expected one patch for topounit {t}, PFT {v}; got {matches}")
            return int(matches[0])

        bare, moss, donor = index(1, 0, 1), index(1, 18, 1), index(2, 18, 2)
        if src.variables["pfts1d_wttopounit"][bare] != 1.0:
            raise ValueError("Expected a fully bare fen in the source restart")
        if src.variables["pfts1d_wttopounit"][moss] != 0.0:
            raise ValueError("Fen moss is already active")
        if src.variables["pfts1d_wttopounit"][donor] <= 0.0:
            raise ValueError("Hummock moss donor is inactive")

    shutil.copy2(source, output)
    try:
        with netCDF4.Dataset(output, "a") as dst:
            weights = ("pfts1d_wtxy", "pfts1d_wtlnd", "pfts1d_wtcol", "pfts1d_wttopounit")
            previous = {name: float(dst.variables[name][bare]) for name in weights}
            for name, var in dst.variables.items():
                if "pft" in var.dimensions and not name.startswith("pfts1d_"):
                    axis = var.dimensions.index("pft")
                    target = [slice(None)] * var.ndim
                    seed = [slice(None)] * var.ndim
                    target[axis], seed[axis] = moss, donor
                    var[tuple(target)] = var[tuple(seed)]
            for name, weight in previous.items():
                dst.variables[name][bare] = 0.0
                dst.variables[name][moss] = weight
            dst.variables["pfts1d_active"][bare] = 0
            dst.variables["pfts1d_active"][moss] = 1
            dst.setncattr("fen_moss_restart_transform", "Fen bare PFT 0 replaced by PFT 18; moss patch state seeded from hummock moss PFT 18")
        print(f"Wrote {output}; fen bare patch {bare} -> moss patch {moss}, donor patch {donor}")
    except Exception:
        os.unlink(output)
        raise


if __name__ == "__main__":
    main()
