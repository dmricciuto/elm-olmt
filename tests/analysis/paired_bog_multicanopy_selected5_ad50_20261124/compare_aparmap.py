#!/usr/bin/env python3
"""Compare selected-five AD50 endpoints before and after APAR remapping."""

from __future__ import annotations

import csv
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


ROOT = Path(__file__).resolve().parent
MEMBERS = [140, 306, 387, 438, 494]


def load(path: Path) -> dict[tuple[int, str, str], dict[str, str]]:
    with path.open(newline="") as stream:
        return {
            (int(row["source_member"]), row["topounit"], row["pft"]): row
            for row in csv.DictReader(stream)
        }


def main() -> None:
    old = load(ROOT / "pre_aparmap_results/final_cycle_summary.csv")
    new = load(ROOT / "aparmap_results/final_cycle_summary.csv")
    comparisons = [
        ("Hollow", "Shrub"),
        ("Hummock", "Shrub"),
        ("Hollow", "Moss"),
        ("Hummock", "Moss"),
    ]
    x = np.arange(len(MEMBERS), dtype=float)
    width = 0.36
    fig, axes = plt.subplots(2, 2, figsize=(12, 8), sharex=True)
    for axis, (topounit, pft) in zip(axes.flat, comparisons):
        before = [
            float(old[(member, topounit, pft)]["year50_npp_gC_m2_yr"])
            for member in MEMBERS
        ]
        after = [
            float(new[(member, topounit, pft)]["year50_npp_gC_m2_yr"])
            for member in MEMBERS
        ]
        axis.bar(x - width / 2, before, width, color="0.72", label="Before")
        axis.bar(x + width / 2, after, width, color="#1b9e77", label="APAR mapped")
        axis.set_title(f"{topounit} {pft}")
        axis.set_ylabel("Year-50 NPP (g C m$^{-2}$ yr$^{-1}$)")
        axis.grid(axis="y", alpha=0.25)
    for axis in axes[-1, :]:
        axis.set_xticks(x, [str(member) for member in MEMBERS])
        axis.set_xlabel("Original LOWMOSS source member")
    axes[0, 0].legend(frameon=False)
    fig.suptitle("Effect of conservative topounit-to-patch APAR mapping")
    fig.tight_layout()
    fig.savefig(ROOT / "aparmap_npp_comparison.png", dpi=180)
    plt.close(fig)


if __name__ == "__main__":
    main()
