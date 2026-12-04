from pathlib import Path
import glob, os
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from netCDF4 import Dataset

ROOT = "/output/e3sm_run"
AD = "SPRMOSS_PDEP_MEMBER1_100AD100FINAL_FIXED2_20261203_US-SPR_ICB1850CNRDCTCBC_ad_spinup"
FINAL = "SPRMOSS_PDEP_MEMBER1_100AD100FINAL_FIXED2_20261203_US-SPR_ICB1850CNPRDCTCBC"
OUT = "/out/combined_spinup_g00001_lai_npp.png"
SECONDS_PER_YEAR = 365.0 * 24 * 3600

PFTS = {3: "Evergreen tree", 5: "Deciduous tree", 14: "Shrub", 18: "Moss overlay (PFT 18)"}
COLORS = {3: "#2f6b56", 5: "#c47a22", 14: "#7a5b9e", 18: "#2e6f8e"}
TOPS = [(1, "Fen"), (2, "Bog hollow"), (3, "Bog hummock")]
series = {(t, p, m): {"ad": [], "final": []}
          for t, _ in TOPS for p in PFTS for m in ("lai", "npp")}

for phase, case, offset in [("ad", AD, 0), ("final", FINAL, 100)]:
    paths = sorted(glob.glob(os.path.join(ROOT, case, "run", "*.elm.h1.*.nc")))
    for path in paths:
        suffix = os.path.basename(path).split(".elm.h1.", 1)[1]
        model_year = int(suffix[:4])
        with Dataset(path) as nc:
            if len(nc.dimensions["time"]) == 0:
                continue
            time = float(nc.variables["time"][0])
            # Year 1 is the initial state (time=0), not a time-mean checkpoint.
            if time <= 0:
                continue
            x = offset + model_year
            top = np.ma.filled(nc.variables["pfts1d_topounit"][:], -1).astype(int)
            pft = np.ma.filled(nc.variables["pfts1d_itype_veg"][:], -1).astype(int)
            physical_wt = np.ma.filled(nc.variables["pfts1d_wtgcell"][:], 0.0).astype(float)
            bgc_wt = np.ma.filled(nc.variables["pfts1d_bgc_wtcol"][:], 0.0).astype(float)
            lai = np.ma.filled(nc.variables["TLAI"][0, :], np.nan).astype(float)
            npp = np.ma.filled(nc.variables["NPP"][0, :], np.nan).astype(float) * SECONDS_PER_YEAR
            for t, _ in TOPS:
                for p in PFTS:
                    wt = bgc_wt if p == 18 else physical_wt
                    ix = np.where((top == t) & (pft == p) & (wt > 0))[0]
                    if len(ix) == 0:
                        continue
                    for metric, values in (("lai", lai), ("npp", npp)):
                        good = ix[np.isfinite(values[ix])]
                        if not len(good):
                            continue
                        w = wt[good]
                        y = float(np.sum(values[good] * w) / np.sum(w))
                        series[(t, p, metric)][phase].append((x, y))

plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10.5})
fig, axes = plt.subplots(3, 2, figsize=(12.8, 8.3), sharex=True, constrained_layout=False)
fig.subplots_adjust(left=0.10, right=0.98, top=0.79, bottom=0.17, hspace=0.35, wspace=0.22)
fig.suptitle("SPRUCE g00001 | combined accelerated + final spinup", fontsize=19, fontweight="bold", y=0.965)
fig.text(0.5, 0.925,
         "PFT-level h1 time means at ~9-year checkpoints. AD completes at year 100; final spinup stops at year 33.",
         ha="center", fontsize=10.5, color="#53686c")

for row, (top, topname) in enumerate(TOPS):
    ax_lai, ax_npp = axes[row]
    for ax in (ax_lai, ax_npp):
        ax.axvspan(1, 100, color="#e9eeec", alpha=0.7, zorder=0)
        ax.axvspan(100, 133, color="#edf3f6", alpha=0.8, zorder=0)
        ax.axvline(100, color="#52686c", linestyle="--", linewidth=1.1, zorder=1)
        ax.grid(axis="y", color="#dce4e1", linewidth=0.7)
        ax.spines[["top", "right"]].set_visible(False)
    for p, label in PFTS.items():
        for metric, ax in (("lai", ax_lai), ("npp", ax_npp)):
            d = series[(top, p, metric)]
            for phase, marker, ls, face in (("ad", "o", "-", COLORS[p]),
                                            ("final", "s", "--", "white")):
                pts = sorted(d[phase])
                if not pts:
                    continue
                xs, ys = zip(*pts)
                ax.plot(xs, ys, color=COLORS[p], linestyle=ls, marker=marker,
                        markersize=4.2, linewidth=1.5, markerfacecolor=face,
                        markeredgecolor=COLORS[p], label=label if phase == "ad" else None)
    ax_lai.set_ylabel(topname + "\nLAI (m² m⁻²)")
    ax_npp.set_ylabel("NPP (g C m⁻² yr⁻¹)")
    ax_lai.set_title("Leaf area index", loc="left", fontsize=12, fontweight="bold")
    ax_npp.set_title("Net primary production", loc="left", fontsize=12, fontweight="bold")
    for ax in (ax_lai, ax_npp):
        ax.set_xlim(1, 133)
        ax.set_xticks([1, 10, 28, 46, 64, 82, 100, 110, 128])
        ax.tick_params(axis="x", labelrotation=0)
        ax.tick_params(axis="x", labelbottom=(row == 2))

for ax in axes[-1, :]:
    ax.set_xlabel("Combined spinup year")

pft_handles = [Line2D([0],[0], color=COLORS[p], marker="o", linewidth=1.6, markersize=4.5, label=lab)
               for p, lab in PFTS.items()]
phase_handles = [Line2D([0],[0], color="#43585d", marker="o", linestyle="-", label="Accelerated (AD)"),
                 Line2D([0],[0], color="#43585d", marker="s", markerfacecolor="white", linestyle="--", label="Final")]
fig.legend(handles=pft_handles + phase_handles, loc="upper center", ncol=6, frameon=False,
           bbox_to_anchor=(0.5, 0.875), fontsize=9)
fig.text(0.5, 0.045,
         "Moss PFT 18 is a BGC overlay. Moss uses biological column weights; vascular PFTs use physical patch-area weights.",
         ha="center", fontsize=9, color="#53686c")
fig.savefig(OUT, dpi=180, facecolor="white")
print(OUT)
for t, name in TOPS:
    for p, label in PFTS.items():
        n = len(series[(t,p,"lai")]["ad"]), len(series[(t,p,"lai")]["final"])
        if n != (0,0): print(name, label, "LAI points AD/final", n)
