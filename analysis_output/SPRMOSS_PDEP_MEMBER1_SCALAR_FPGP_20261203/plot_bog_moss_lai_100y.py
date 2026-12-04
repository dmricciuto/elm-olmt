#!/usr/bin/env python3
"""Plot annual bog moss LAI from the 100-year scalar-FPG_P spinup."""

from pathlib import Path
import re

import matplotlib.pyplot as plt
import numpy as np
from netCDF4 import Dataset


RUN = Path(
    "/output/e3sm_run/"
    "SPRMOSS_PDEP_MEMBER1_SCALAR_FPGP_20261203_US-SPR_ICB1850CNPRDCTCBC/run"
)
SURFACE = RUN / "surfdata.nc"
OUT = Path(
    "/code/elm-olmt/analysis_output/"
    "SPRMOSS_PDEP_MEMBER1_SCALAR_FPGP_20261203"
)
OUT.mkdir(parents=True, exist_ok=True)

# Topounit ids on the PFT history axis are one-based. Identify the two bog
# units from the generated surface file; lower elevation is the hollow and
# higher elevation is the hummock. The fen is excluded from the bog mean.
with Dataset(SURFACE) as ds:
    is_bog = np.asarray(ds["TopounitIsBog"][:, 0]).astype(bool)
    area = np.asarray(ds["TopounitFracArea"][:, 0], dtype=float)
    elevation = np.asarray(ds["TopounitAveElv"][:, 0], dtype=float)
bog_ids0 = np.flatnonzero(is_bog)
if len(bog_ids0) != 2:
    raise RuntimeError(f"Expected two bog topounits; found {len(bog_ids0)}")
ordered_bog = bog_ids0[np.argsort(elevation[bog_ids0])]
hollow_id, hummock_id = (int(v + 1) for v in ordered_bog)
bog_weights = area[ordered_bog]
bog_weights = bog_weights / bog_weights.sum()

files = sorted(RUN.glob("*.elm.h3.*.nc"))
year_file = re.compile(r"\.elm\.h3\.(\d{4})-")
annual = {}
for path in files:
    match = year_file.search(path.name)
    if not match:
        continue
    year = int(match.group(1))
    if not 1 <= year <= 100:
        continue
    with Dataset(path) as ds:
        pft_type = np.asarray(ds["pfts1d_itype_veg"][:])
        topounit = np.asarray(ds["pfts1d_topounit"][:])
        moss = (pft_type == 18)
        lai = np.ma.filled(ds["TLAI"][:, :], np.nan)
        values = {}
        for unit_id in (hollow_id, hummock_id):
            indices = np.flatnonzero(moss & (topounit == unit_id))
            if len(indices) != 1:
                raise RuntimeError(
                    f"{path.name}: expected one PFT-18 entry for topounit "
                    f"{unit_id}; got {len(indices)}"
                )
            values[unit_id] = float(np.nanmean(lai[:, indices[0]]))
        annual[year] = values

years = np.arange(1, 101)
missing = sorted(set(years) - annual.keys())
if missing:
    raise RuntimeError(f"Missing annual history files for years: {missing}")
hollow = np.array([annual[y][hollow_id] for y in years])
hummock = np.array([annual[y][hummock_id] for y in years])
bog_mean = bog_weights[0] * hollow + bog_weights[1] * hummock

csv_path = OUT / "bog_moss_lai_annual_100y.csv"
np.savetxt(
    csv_path,
    np.column_stack([years, hollow, hummock, bog_mean]),
    delimiter=",",
    header="final_spinup_year,hollow_moss_tlai,hummock_moss_tlai,bog_area_weighted_moss_tlai",
    comments="",
    fmt=["%d", "%.6f", "%.6f", "%.6f"],
)

fig, ax = plt.subplots(figsize=(10.5, 5.8), constrained_layout=True)
ax.plot(years, hollow, color="#d97706", lw=1.8, label=f"Hollow (topounit {hollow_id})")
ax.plot(years, hummock, color="#2563a6", lw=1.8, label=f"Hummock (topounit {hummock_id})")
ax.plot(years, bog_mean, color="#263238", lw=2.6, ls="--", label="Bog area-weighted mean")
ax.set_xlim(1, 100)
ax.set_xlabel("Final-spinup year")
ax.set_ylabel("Annual mean moss TLAI (m² m⁻²)")
ax.set_title("SPRUCE bog moss LAI during the 100-year final spinup")
ax.grid(True, alpha=0.25)
ax.legend(frameon=True, loc="best")
ax.text(
    0.01,
    0.02,
    "Daily history annual means; fen excluded. Bog mean uses topounit area fractions.",
    transform=ax.transAxes,
    ha="left",
    va="bottom",
    fontsize=9,
    color="#444444",
)
fig.savefig(OUT / "bog_moss_lai_annual_100y.png", dpi=180)
print(f"Wrote {OUT / 'bog_moss_lai_annual_100y.png'}")
print(f"Wrote {csv_path}")
print(
    f"Topounits: hollow={hollow_id}, hummock={hummock_id}; "
    f"bog weights hollow={bog_weights[0]:.4f}, hummock={bog_weights[1]:.4f}"
)
print(
    f"Year 1 LAI (hollow/hummock/bog mean): "
    f"{hollow[0]:.3f}/{hummock[0]:.3f}/{bog_mean[0]:.3f}"
)
print(
    f"Year 100 LAI (hollow/hummock/bog mean): "
    f"{hollow[-1]:.3f}/{hummock[-1]:.3f}/{bog_mean[-1]:.3f}"
)
