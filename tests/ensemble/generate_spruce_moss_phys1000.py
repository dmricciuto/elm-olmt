#!/usr/bin/env python3
"""Reproducible 0.5--1.5x Latin-hypercube samples for SPRUCE moss physiology.

Member 1 is the unperturbed parameter-file control. Remaining members form
an independent, linearly scaled Latin hypercube for the selected PFT entries.
The generated parameter-list and sample files use OLMT's whitespace format.
"""

import argparse
import random
from pathlib import Path


PARAMETERS = [
    ("flnr", 14),  # deciduous shrub
    ("flnr", 3),  # evergreen tree
    ("br_mr_pft", 14),  # deciduous shrub
    ("br_mr_pft", 18),  # Sphagnum
    ("br_mr_pft", 3),  # evergreen tree
]


def read_parameter(path, name, pft):
    try:
        import h5py

        with h5py.File(path) as dataset:
            return float(dataset[name][pft])
    except ImportError:
        from netCDF4 import Dataset

        with Dataset(path) as dataset:
            return float(dataset.variables[name][pft])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--paramfile", type=Path, required=True)
    parser.add_argument("--outdir", type=Path, required=True)
    parser.add_argument("--members", type=int, default=1000)
    parser.add_argument("--seed", type=int, default=20261112)
    parser.add_argument("--tag", default="SPRUCE_moss_phys1000_20261112",
                        help="Stem embedded in generated OLMT filenames")
    parser.add_argument("--include-deciduous-tree-mr", action="store_true")
    args = parser.parse_args()
    if args.members < 2:
        parser.error("members must be at least 2 to include the default control")

    parameters = list(PARAMETERS)
    if args.include_deciduous_tree_mr:
        parameters.append(("br_mr_pft", 5))
    baselines = [read_parameter(args.paramfile, name, pft) for name, pft in parameters]
    if any(value <= 0 for value in baselines):
        raise ValueError("All sampled baselines must be positive")

    args.outdir.mkdir(parents=True, exist_ok=True)
    parm_path = args.outdir / f"parm_list_{args.tag}.txt"
    samples_path = args.outdir / f"samples_{args.tag}.txt"
    with parm_path.open("w") as stream:
        stream.write("# name  pft_index  minimum  maximum; PFT indices match clm_params.nc\n")
        for (name, pft), baseline in zip(parameters, baselines):
            stream.write(f"{name:<16} {pft:>2} {0.5 * baseline:.17g} {1.5 * baseline:.17g}\n")

    rng = random.Random(args.seed)
    count = args.members - 1
    # One shuffled stratum per member and parameter; the exact default is row 1.
    columns = []
    for baseline in baselines:
        values = [baseline * (0.5 + (stratum + rng.random()) / count)
                  for stratum in range(count)]
        rng.shuffle(values)
        columns.append(values)
    with samples_path.open("w") as stream:
        stream.write("# " + " ".join(f"{name}_pft{pft}" for name, pft in parameters) + "\n")
        stream.write(" ".join(f"{value:.17g}" for value in baselines) + "\n")
        for member in range(count):
            stream.write(" ".join(f"{column[member]:.17g}" for column in columns) + "\n")

    for (name, pft), baseline in zip(parameters, baselines):
        print(f"{name}[{pft}]={baseline:.17g}; bounds={0.5 * baseline:.17g},"
              f"{1.5 * baseline:.17g}")
    print(f"Wrote {args.members} members to {samples_path}")
    print(f"Parameter mapping: {parm_path}")


if __name__ == "__main__":
    main()
