#!/usr/bin/env python3
"""Read only the requested cell from the original GSWP3 monthly grids."""
import csv
import glob
import hashlib
import os
import sys
from datetime import datetime

import numpy as np
from netCDF4 import Dataset, num2date

ROOT = "/projects/hpcl-cli185/world-shared/e3sm/inputdata/atm/datm7/atm_forcing.datm7.GSWP3.0.5d.v2.c180716"
OUT = sys.argv[1]
MAP = {
    "Precip3Hrly": ("PRECTmms", "*.Prec.*{year}-{month:02d}.nc"),
    "Solar3Hrly": ("FSDS", "*.Solr.*{year}-{month:02d}.nc"),
    "TPHWL3Hrly": (None, "*.TPQWL.*{year}-{month:02d}.nc"),
}
records = []
files = []
for year in range(2004, 2007):
    for month in range(1, 13):
        monthly = {}
        tprec = tsolar = tstate = None
        for folder, (forced_name, pattern) in MAP.items():
            paths = glob.glob(os.path.join(ROOT, folder, pattern.format(year=year, month=month)))
            if len(paths) != 1:
                raise RuntimeError(f"Expected one file for {folder} {year}-{month:02d}: {paths}")
            path = paths[0]
            files.append(path)
            with Dataset(path) as ds:
                if folder == "TPHWL3Hrly":
                    names = ["TBOT", "PSRF", "WIND", "QBOT", "FLDS"]
                else:
                    names = [forced_name]
                tvar = ds.variables["time"] if "time" in ds.variables else ds.variables["DTIME"]
                times = num2date(tvar[:], tvar.units, calendar=getattr(tvar, "calendar", "noleap"))
                if folder == "Precip3Hrly": tprec = times
                if folder == "Solar3Hrly": tsolar = times
                if folder == "TPHWL3Hrly": tstate = times
                # Coordinate metadata is checked against the assignment.
                for name in names:
                    if name not in ds.variables:
                        raise RuntimeError(f"{name} absent from {path}; vars={list(ds.variables)}")
                    var = ds.variables[name]
                    data = np.asarray(var[:, 316, 408]).astype(float).ravel()
                    if len(data) != len(times):
                        raise RuntimeError(f"Time/data length mismatch {path} {name}")
                    monthly[name] = data
                if folder == "TPHWL3Hrly":
                    lat = ds.variables["lat"][316] if "lat" in ds.variables else ds.variables["LATIXY"][316, 408]
                    lon = ds.variables["lon"][408] if "lon" in ds.variables else ds.variables["LONGXY"][316, 408]
                    if abs(float(lat) - 68.25) > 0.01 or abs(((float(lon)-204.25+180)%360)-180) > 0.01:
                        raise RuntimeError(f"Unexpected grid coordinate {lat}, {lon}")
        if not (len(tprec) == len(tsolar) == len(tstate)):
            raise RuntimeError(f"Monthly lengths differ {year}-{month:02d}")
        for i in range(len(tprec)):
            fmt = lambda t: f"{t.year:04d}-{t.month:02d}-{t.day:02d} {t.hour:02d}:{t.minute:02d}:{t.second:02d}"
            records.append([fmt(tstate[i]), fmt(tsolar[i])] + [monthly[n][i] for n in ["PRECTmms", "FSDS", "TBOT", "PSRF", "WIND", "QBOT", "FLDS"]])

with open(OUT, "w", newline="") as f:
    w = csv.writer(f)
    names = ["PRECTmms", "FSDS", "TBOT", "PSRF", "WIND", "QBOT", "FLDS"]
    w.writerow(["time_state", "time_solar"] + names)
    w.writerows(records)
with open(OUT + ".sha256", "w") as f:
    for path in sorted(set(files)):
        h = hashlib.sha256()
        with open(path, "rb") as src:
            for chunk in iter(lambda: src.read(8 * 1024 * 1024), b""):
                h.update(chunk)
        f.write(f"{h.hexdigest()}  {path}\n")
print(f"rows={len(records)} output={OUT}")
