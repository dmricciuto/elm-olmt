#!/usr/bin/env python3
"""Plot four hummock PFT LAI trajectories from Pathfinder-extracted histories."""
import csv
from collections import defaultdict
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

HERE = Path(__file__).resolve().parent
CSV = HERE / "hummock_all_bog_pfts_tlai_spinup.csv"
OUT = HERE / "hummock_all_bog_pfts_tlai_spinup"
PFTS = [(3, "Evergreen tree"), (5, "Deciduous tree"),
        (14, "Shrub"), (18, "Moss overlay")]

rows = list(csv.DictReader(CSV.open()))
all_members = sorted({r["member"] for r in rows})
final_max = {}
for member in all_members:
    xs = [float(r["spinup_elapsed_year"]) for r in rows
          if r["member"] == member and r["phase"] == "Final"]
    final_max[member] = max(xs) if xs else float("nan")
complete = sum(np.isfinite(x) and x >= 190 for x in final_max.values())

plt.rcParams.update({"font.size": 10, "axes.titlesize": 12,
                     "axes.labelsize": 10, "legend.fontsize": 9})
fig, axes = plt.subplots(2, 2, figsize=(13, 8.3), sharex=True)
axes = axes.ravel()

for ax, (pft_id, label) in zip(axes, PFTS):
    subset = [r for r in rows if int(r["pft_id"]) == pft_id and r["TLAI"]]
    grouped = defaultdict(list)
    by_member = defaultdict(list)
    for r in subset:
        x = round(float(r["spinup_elapsed_year"]), 6)
        y = float(r["TLAI"])
        grouped[x].append(y)
        by_member[r["member"]].append((x, y))

    # Phase backgrounds and boundary match the reference figure.
    ax.axvspan(0, 100, color="#e8f0f7", zorder=0)
    ax.axvspan(100, 200, color="#f4f0e8", zorder=0)

    for member, points in by_member.items():
        points.sort()
        xx, yy = zip(*points)
        ax.plot(xx, yy, color="#557a9d", alpha=0.13, linewidth=0.75, zorder=1)

    xs = np.array(sorted(grouped))
    p10 = np.array([np.nanpercentile(grouped[x], 10) for x in xs])
    p50 = np.array([np.nanpercentile(grouped[x], 50) for x in xs])
    p90 = np.array([np.nanpercentile(grouped[x], 90) for x in xs])
    ax.fill_between(xs, p10, p90, color="#4f7ea8", alpha=0.22,
                    label="10th–90th percentile", zorder=2)
    ax.plot(xs, p50, color="#174f7e", linewidth=2.4,
            label="Ensemble median", zorder=3)
    ax.axvline(100, color="#b53636", linestyle="--", linewidth=1.5, zorder=4)
    ax.set_title(label)
    ax.set_ylabel("TLAI (m² m⁻²)")
    ax.grid(True, alpha=0.25)
    ax.set_xlim(0, 200)
    ax.set_ylim(bottom=0)

for ax in axes[2:]:
    ax.set_xlabel("Cumulative spinup year")
for ax in axes:
    ax.text(0.5, 0.965, "AD spinup", transform=ax.transAxes,
            ha="center", va="top", color="#4c5966", fontsize=9)
    ax.text(0.75, 0.965, "Final spinup", transform=ax.transAxes,
            ha="center", va="top", color="#4c5966", fontsize=9)

axes[0].legend(loc="upper left", frameon=True)
fig.suptitle(
    "SPRUCE 43-member spinup — hummock PFT leaf area index\n"
    f"Pathfinder histories; final spinup reached its last saved decade for {complete}/{len(all_members)} members\n"
    "x=100 is the final-spinup restart snapshot; subsequent final-spinup records are interval means",
    fontsize=13, y=0.99)
fig.tight_layout(rect=(0, 0, 1, 0.95))
fig.savefig(OUT.with_suffix(".png"), dpi=200, bbox_inches="tight")
fig.savefig(OUT.with_suffix(".pdf"), bbox_inches="tight")
print(f"members={len(all_members)}, final-decade-history={complete}")
print(OUT.with_suffix(".png"))
print(OUT.with_suffix(".pdf"))
