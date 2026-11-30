#!/usr/bin/env python3
"""Read-only Pathfinder extraction for the 512-member thin-snow AD100 run.

Run from the workstation with:
  ssh pflogin '/projects/hpcl-cli185/proj-shared/zdr/conda/envs/OLMT_pf/bin/python -' \
    < extract_pathfinder.py > pathfinder_extraction.json

The script prints only data read from the assigned Pathfinder paths. It never
writes on Pathfinder. NetCDF metrics use the year-100 annual-mean h1 snapshot.
"""
import glob
import hashlib
import json
import os
import re
import sys
from pathlib import Path

import numpy as np
import xarray as xr

ROOT = Path("/scratch/hpcl-cli185/zdr/e3sm_run/UQ/ensembles/") / (
    "SPRMOSS_PHYS512_LOWMOSS_THINSNOWFIX100AD_20261130_"
    "US-SPR_ICB1850CNRDCTCBC_ad_spinup"
)
SAMPLES = Path("/projects/hpcl-cli185/proj-shared/zdr/elm-olmt/tests/ensemble/") / (
    "samples_SPRUCE_moss_phys512_lowmoss_20261112.txt"
)
PARAM_LIST = Path("/projects/hpcl-cli185/proj-shared/zdr/elm-olmt/tests/ensemble/") / (
    "parm_list_SPRUCE_moss_phys512_lowmoss_20261112.txt"
)
PREFIX = "SPRMOSS_PHYS512_LOWMOSS_THINSNOWFIX100AD_20261130_US-SPR_ICB1850CNRDCTCBC_ad_spinup"
EXPECTED = 512
PFTS = {3: "evergreen_tree", 5: "deciduous_tree", 14: "shrub", 18: "moss_overlay"}
FATAL = re.compile(r"balance error|elm model is stopping|ENDRUN:ERROR|FATAL|shr_abort_abort", re.I)


def sha256(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def lines_with_fatal(logs):
    matches = []
    for path in logs:
        try:
            # Fatal model termination is written at the end of lnd.log. Read a
            # bounded tail so auditing 512 multi-year logs stays practical.
            with path.open("rb") as stream:
                size = os.fstat(stream.fileno()).st_size
                offset = max(0, size - 512 * 1024)
                stream.seek(offset)
                data = stream.read()
            text = data.decode("utf-8", errors="replace")
            for line_no, line in enumerate(text.splitlines(), 1):
                if FATAL.search(line):
                    matches.append({"file": path.name, "tail_byte_offset": offset,
                                    "tail_line_number": line_no, "text": line.strip()[:400]})
        except OSError as exc:
            matches.append({"file": path.name, "line": None, "text": f"read error: {exc}"})
    return matches


sample = np.loadtxt(SAMPLES, comments="#")
if sample.shape != (EXPECTED, 5):
    raise RuntimeError(f"sample matrix shape {sample.shape}, expected (512, 5)")
parameter_specs = []
for line in PARAM_LIST.read_text().splitlines():
    line = line.split("#", 1)[0].strip()
    if line:
        name, pft_index, lower, upper = line.split()
        parameter_specs.append({"name": name, "pft_index": int(pft_index),
                                "minimum": float(lower), "maximum": float(upper)})
if len(parameter_specs) != 5:
    raise RuntimeError(f"expected five parameters, got {len(parameter_specs)}")
out = {
    "ensemble_root": str(ROOT),
    "sample_source": str(SAMPLES), "sample_sha256": sha256(SAMPLES),
    "parameter_list_source": str(PARAM_LIST), "parameter_list_sha256": sha256(PARAM_LIST),
    "sample_shape": list(sample.shape), "parameter_specs": parameter_specs,
    "members": [], "surface_topounit_metadata": None,
}

for number in range(1, EXPECTED + 1):
    if number == 1 or number % 64 == 0:
        print(f"processed through member {number - 1}", file=sys.stderr, flush=True)
    member = f"g{number:05d}"
    d = ROOT / member
    h1_files = sorted(d.glob(f"{PREFIX}.elm.h1.*.nc"))
    h0_files = sorted(d.glob(f"{PREFIX}.elm.h0.*.nc"))
    restart_files = sorted(d.glob(f"{PREFIX}.elm.r.*.nc"))
    terminal_h1 = sorted(d.glob(f"{PREFIX}.elm.h1.0101-01-01-00000.nc"))
    year1_h1 = sorted(d.glob(f"{PREFIX}.elm.h1.0001-01-01-00000.nc"))
    terminal_restart = sorted(d.glob(f"{PREFIX}.elm.r.0101-01-01-00000.nc"))
    logs = sorted(d.glob("lnd.log*")) + ([d / "e3sm_log.txt"] if (d / "e3sm_log.txt").exists() else [])
    row = {
        "member": member, "member_number": number,
        "h1_files": [p.name for p in h1_files],
        "last_history_filename": h1_files[-1].name if h1_files else "",
        "h0_files": [p.name for p in h0_files],
        "restart_files": [p.name for p in restart_files],
        "terminal_h1": bool(terminal_h1), "year1_h1": bool(year1_h1),
        "terminal_restart": bool(terminal_restart),
        "last_restart_filename": restart_files[-1].name if restart_files else "",
        "log_files": [p.name for p in logs], "fatal_log_lines": lines_with_fatal(logs),
        "metrics": {}, "history_error": "", "mapping_error": "",
    }
    if not d.is_dir():
        row["status"] = "missing_member_directory"
    elif terminal_h1 and terminal_restart:
        row["status"] = "terminal_year_100_snapshot_and_restart"
    elif terminal_h1:
        row["status"] = "terminal_history_without_restart"
    elif year1_h1 or restart_files:
        row["status"] = "partial_before_terminal_year_100"
    else:
        row["status"] = "no_history_or_restart"

    parameter_file = d / f"clm_params_{number:05d}.nc"
    row["parameter_file"] = str(parameter_file)
    row["parameter_file_exists"] = parameter_file.is_file()
    row["parameter_values"] = []
    if parameter_file.is_file():
        try:
            with xr.open_dataset(parameter_file, decode_times=False) as pds:
                actual = []
                for spec_index, spec in enumerate(parameter_specs):
                    if number == 1:
                        spec["units"] = pds[spec["name"]].attrs.get("units", "not specified in NetCDF")
                        spec["long_name"] = pds[spec["name"]].attrs.get("long_name", "")
                    v = np.asarray(pds[spec["name"]].values, dtype=float)
                    actual.append(float(v[spec["pft_index"]]) if v.ndim else float(v))
                row["parameter_values"] = actual
                matches = np.flatnonzero(np.all(np.isclose(sample, actual, rtol=1e-11, atol=1e-15), axis=1))
                row["sample_row_match"] = int(matches[0] + 1) if len(matches) == 1 else None
                row["sample_mapping_verified"] = bool(len(matches) == 1 and matches[0] == number - 1)
                if not row["sample_mapping_verified"]:
                    row["mapping_error"] = f"matches={matches.tolist()} expected_row={number}"
        except Exception as exc:
            row["mapping_error"] = repr(exc)
            row["sample_mapping_verified"] = False
    else:
        row["sample_mapping_verified"] = False
        row["mapping_error"] = "staged member-specific parameter file missing"

    if terminal_h1:
        try:
            if len(terminal_h1) != 1:
                raise ValueError(f"expected 1 terminal h1 file, got {len(terminal_h1)}")
            with xr.open_dataset(terminal_h1[0], decode_times=True) as ds:
                required = ["TLAI", "NPP", "time", "time_bounds", "pfts1d_itype_veg",
                            "pfts1d_topounit", "pfts1d_active", "pfts1d_bgc_active",
                            "pfts1d_wtcol", "pfts1d_bgc_wtcol", "topo1d_wtgcell"]
                missing = [v for v in required if v not in ds]
                if missing:
                    raise ValueError("missing fields " + ",".join(missing))
                if ds.TLAI.attrs.get("units") != "1" or ds.NPP.attrs.get("units") != "gC/m^2/s":
                    raise ValueError(f"unexpected units TLAI={ds.TLAI.attrs.get('units')} NPP={ds.NPP.attrs.get('units')}")
                if ds.sizes.get("time") != 1:
                    raise ValueError(f"terminal snapshot time count {ds.sizes.get('time')}")
                b = ds.time_bounds.values[0]
                duration = float((b[1] - b[0]).total_seconds())
                year_label = str(ds.time.values[0])
                weights = np.asarray(ds.topo1d_wtgcell.values, dtype=float)
                metrics = {}
                for topo in (1, 2, 3):
                    metrics[f"topo{topo}_gridcell_weight"] = float(weights[topo - 1])
                    for pft, pft_name in PFTS.items():
                        active_name = "pfts1d_bgc_active" if pft == 18 else "pfts1d_active"
                        mask = ((ds.pfts1d_itype_veg.values == pft) &
                                (ds.pfts1d_topounit.values == topo) &
                                ds[active_name].values.astype(bool))
                        ix = np.flatnonzero(mask)
                        lai = np.asarray(ds.TLAI.values[0, ix], dtype=float)
                        npp_rate = np.asarray(ds.NPP.values[0, ix], dtype=float)
                        pwt = (np.asarray(ds.pfts1d_bgc_wtcol.values[ix], dtype=float) if pft == 18 else
                               np.asarray(ds.pfts1d_wtcol.values[ix], dtype=float))
                        good = np.isfinite(lai) & np.isfinite(npp_rate) & np.isfinite(pwt) & (pwt >= 0)
                        if len(ix) == 0 or not np.any(good) or pwt[good].sum() <= 0:
                            metrics[f"topo{topo}_{pft_name}_tlai"] = None
                            metrics[f"topo{topo}_{pft_name}_npp_gC_m2_yr"] = None
                            metrics[f"topo{topo}_{pft_name}_active_records"] = int(len(ix))
                        else:
                            metrics[f"topo{topo}_{pft_name}_tlai"] = float(np.average(lai[good], weights=pwt[good]))
                            annual_npp = npp_rate[good] * duration
                            metrics[f"topo{topo}_{pft_name}_npp_gC_m2_yr"] = float(np.average(annual_npp, weights=pwt[good]))
                            metrics[f"topo{topo}_{pft_name}_active_records"] = int(len(ix))
                # 1=fen by TopounitIsBog=0; 2/3 are bog. Topo 2 is hollow,
                # topo 3 is hummock, confirmed by TopounitAveElv from surfdata.
                for pft_name in PFTS.values():
                    for variable, suffix in [("tlai", "tlai"), ("npp_gC_m2_yr", "npp_gC_m2_yr")]:
                        vals = [metrics[f"topo{topo}_{pft_name}_{variable}"] for topo in (2, 3)]
                        available = [(weights[topo - 1], val) for topo, val in zip((2, 3), vals) if val is not None]
                        denom = sum(w for w, _ in available)
                        metrics[f"bog_{pft_name}_{suffix}"] = (sum(w * v for w, v in available) / denom if denom else None)
                metrics["time_coordinate"] = year_label
                metrics["time_bounds_start"] = str(b[0])
                metrics["time_bounds_end"] = str(b[1])
                metrics["time_bounds_duration_seconds"] = duration
                metrics["npp_units"] = ds.NPP.attrs.get("units")
                metrics["tlai_units"] = ds.TLAI.attrs.get("units")
                metrics["calendar"] = ds.time.encoding.get("calendar", ds.time.attrs.get("calendar", ""))
                metrics["pft_topounit_weights"] = "vascular: pfts1d_wtcol; moss overlay: pfts1d_bgc_wtcol"
                row["metrics"] = metrics
        except Exception as exc:
            row["history_error"] = repr(exc)

    if out["surface_topounit_metadata"] is None:
        surf = d / f"surfdata_{number:05d}.nc"
        if surf.is_file():
            try:
                with xr.open_dataset(surf, decode_times=False) as sds:
                    out["surface_topounit_metadata"] = {
                        "source_member": member,
                        "TopounitIsBog": np.asarray(sds.TopounitIsBog.values).astype(int).reshape(-1).tolist(),
                        "TopounitFracArea": np.asarray(sds.TopounitFracArea.values, dtype=float).reshape(-1).tolist(),
                        "TopounitAveElv_m_asl": np.asarray(sds.TopounitAveElv.values, dtype=float).reshape(-1).tolist(),
                        "mapping": {"1": "fen (TopounitIsBog=0)", "2": "hollow (bog, lower elevation)",
                                    "3": "hummock (bog, higher elevation)"},
                    }
            except Exception as exc:
                out["surface_topounit_metadata"] = {"error": repr(exc)}
    out["members"].append(row)

print(json.dumps(out, separators=(",", ":"), default=str))
