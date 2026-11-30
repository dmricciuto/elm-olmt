#!/usr/bin/env python3
"""Read final saved h1 times only for nonterminal members on Pathfinder.

Run with:
  ssh pflogin '/projects/hpcl-cli185/proj-shared/zdr/conda/envs/OLMT_pf/bin/python -' \
    < extract_partial_dates.py > partial_history_end_dates.json

All 512 directory names are checked, but only members without a terminal
0101 h1 file have their saved h1 time coordinates opened.
"""
import glob
import json
from pathlib import Path

import numpy as np

import xarray as xr

ROOT = Path("/scratch/hpcl-cli185/zdr/e3sm_run/UQ/ensembles/") / (
    "SPRMOSS_PHYS512_LOWMOSS_THINSNOWFIX100AD_20261130_"
    "US-SPR_ICB1850CNRDCTCBC_ad_spinup"
)
PREFIX = "SPRMOSS_PHYS512_LOWMOSS_THINSNOWFIX100AD_20261130_US-SPR_ICB1850CNRDCTCBC_ad_spinup"
out = []

def noleap_date(days_since_0001):
    """Format noleap days since 0001-01-01 as an ISO date-time."""
    day_number = float(days_since_0001)
    whole_day = int(np.floor(day_number + 1e-10))
    fraction = day_number - whole_day
    year = whole_day // 365 + 1
    doy = whole_day % 365
    month_lengths = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]
    month = 1
    for n_days in month_lengths:
        if doy < n_days:
            break
        doy -= n_days
        month += 1
    seconds = int(round(fraction * 86400))
    hour, rem = divmod(seconds, 3600)
    minute, second = divmod(rem, 60)
    return f"{year:04d}-{month:02d}-{doy + 1:02d}T{hour:02d}:{minute:02d}:{second:02d}"

for i in range(1, 513):
    member = f"g{i:05d}"
    d = ROOT / member
    terminal = list(d.glob(f"{PREFIX}.elm.h1.0101-01-01-00000.nc"))
    if terminal:
        continue
    files = sorted(d.glob(f"{PREFIX}.elm.h1.*.nc"))
    restarts = sorted(d.glob(f"{PREFIX}.elm.r.*.nc"))
    row = {"member": member, "h1_files": [p.name for p in files],
           "last_restart_filename": restarts[-1].name if restarts else "",
           "last_history_time": "", "last_time_bounds_start": "",
           "last_time_bounds_end": "", "last_time_raw_days": None,
           "last_bounds_raw_days": [], "time_units": "", "calendar": "",
           "history_time_records": 0, "history_read_error": ""}
    if files:
        try:
            with xr.open_dataset(files[-1], decode_times=False) as ds:
                row["history_time_records"] = int(ds.sizes.get("time", 0))
                if ds.sizes.get("time", 0):
                    raw_time = float(ds.time.values[-1])
                    raw_bounds = [float(x) for x in ds.time_bounds.values[-1, :]]
                    units = ds.time.attrs.get("units", "")
                    calendar = ds.time.attrs.get("calendar", "noleap")
                    if units != "days since 0001-01-01 00:00:00" or calendar not in ("noleap", "365_day"):
                        raise ValueError(f"unexpected time encoding units={units!r} calendar={calendar!r}")
                    row["last_time_raw_days"] = raw_time
                    row["last_bounds_raw_days"] = raw_bounds
                    row["time_units"] = units
                    row["calendar"] = calendar
                    row["last_history_time"] = noleap_date(raw_time)
                    row["last_time_bounds_start"] = noleap_date(raw_bounds[0])
                    row["last_time_bounds_end"] = noleap_date(raw_bounds[1])
        except Exception as exc:
            row["history_read_error"] = repr(exc)
    out.append(row)
print(json.dumps(out, separators=(",", ":"), default=str))
