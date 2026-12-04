"""Inspect treatment HR and its controls in the recent SPRUCE full runs."""

from pathlib import Path

import netCDF4
import numpy as np


ROOT = Path("/output/e3sm_run")
PREFIX = "M126S112FULL_20261022_US-SPR_ICB20TRCNPRDCTCBC_"
TREATMENTS = ("T0.00", "T2.25", "T4.50", "T6.75", "T9.00")
SECONDS_PER_YEAR = 365 * 86400
FIELDS = ("HR", "LITHR", "SOMHR", "FCH4", "NPP", "LITFALL", "LITR1C",
          "LITR2C", "LITR3C", "DOMC", "SMIN_NH4", "ZWT", "FPI", "FPI_P",
          "FPG", "GROSS_NMIN", "ACTUAL_IMMOB")
profiles = {}


def mean(data):
    return float(np.ma.mean(np.ma.array(data)))


for treatment in TREATMENTS:
    case = PREFIX + treatment
    run = ROOT / case / "run"
    daily, annual = [], []
    for year in range(2019, 2024):
        path = run / f"{case}.elm.h1.{year}-01-01-00000.nc"
        if not path.exists():
            continue
        with netCDF4.Dataset(path) as ds:
            top = np.asarray(ds.variables["cols1d_topounit"][:])
            weight = np.asarray(ds.variables["cols1d_wtgcell"][:])
            bog = np.isin(top, (2, 3))
            w = weight[bog] / weight[bog].sum()
            hr = np.ma.array(ds.variables["HR"][:, bog])
            zwt = np.ma.array(ds.variables["ZWT"][:, bog])
            temp = np.ma.array(ds.variables["TSOI"][:, 0, bog])
            daily.append((mean(np.ma.sum(hr * w, axis=1)) * SECONDS_PER_YEAR,
                          mean(np.ma.sum(zwt * w, axis=1)),
                          mean(np.ma.sum(temp * w, axis=1)) - 273.15))

        # h0 dated January of the following year covers this calendar year.
        h0 = run / f"{case}.elm.h0.{year + 1}-01-01-00000.nc"
        with netCDF4.Dataset(h0) as ds:
            row = {name: mean(ds.variables[name][:]) for name in FIELDS}
            row["levgrnd"] = np.asarray(ds.variables["levgrnd"][:])
            for name in ("O_SCALAR", "T_SCALAR", "W_SCALAR", "TSOI", "HR_vr",
                         "LITR1C_vr", "LITR2C_vr", "LITR3C_vr", "SOIL1C_vr",
                         "SOIL2C_vr", "SOIL3C_vr", "SOIL4C_vr", "DOMC_vr"):
                row[name] = np.ma.array(ds.variables[name][0, :, 0]).filled(np.nan)
            annual.append(row)

    if not daily:
        continue
    d = np.mean(daily, axis=0)
    a = {name: float(np.mean([row[name] for row in annual])) for name in FIELDS}
    profiles[treatment] = {
        name: np.mean([row[name] for row in annual], axis=0)
        for name in ("levgrnd", "O_SCALAR", "T_SCALAR", "W_SCALAR", "TSOI",
                     "HR_vr", "LITR1C_vr", "LITR2C_vr", "LITR3C_vr",
                     "SOIL1C_vr", "SOIL2C_vr", "SOIL3C_vr", "SOIL4C_vr",
                     "DOMC_vr")
    }
    print(treatment, f"bog_HR={d[0]:.2f}", f"bog_ZWT={d[1]:.3f}",
          f"bog_topsoil_C={d[2]:.2f}",
          *(f"{name}={a[name] * SECONDS_PER_YEAR if name in ('HR','LITHR','SOMHR','FCH4','NPP','LITFALL','GROSS_NMIN','ACTUAL_IMMOB') else a[name]:.2f}"
            for name in FIELDS))
    for scalar in ("O_SCALAR", "T_SCALAR", "W_SCALAR", "TSOI", "HR_vr",
                   "LITR1C_vr", "LITR2C_vr", "LITR3C_vr", "SOIL1C_vr",
                   "SOIL2C_vr", "SOIL3C_vr", "SOIL4C_vr", "DOMC_vr"):
        profile = np.mean([row[scalar] for row in annual], axis=0)
        print(" ", scalar, " ".join(f"{x:.5g}" for x in profile[:8]))

if "T0.00" in profiles and "T9.00" in profiles:
    reference = profiles["T0.00"]
    warmed = profiles["T9.00"]
    z = reference["levgrnd"]
    dz = np.empty_like(z)
    dz[0] = (z[0] + z[1]) / 2
    dz[1:-1] = (z[2:] - z[:-2]) / 2
    dz[-1] = z[-1] - z[-2]
    print("layer depth_m dz_m HR_T0_gC_m2_yr HR_T9_gC_m2_yr ratio delta")
    for j in range(8):
        h0 = reference["HR_vr"][j] * dz[j] * SECONDS_PER_YEAR
        h9 = warmed["HR_vr"][j] * dz[j] * SECONDS_PER_YEAR
        print(j + 1, f"{z[j]:.3f}", f"{dz[j]:.3f}", f"{h0:.2f}",
              f"{h9:.2f}", f"{h9 / h0:.2f}", f"{h9 - h0:+.2f}")
