#!/usr/bin/env python3
"""Verify the paired mature-restart OLMT preflight differs only by its switch."""

from __future__ import annotations

import argparse
from pathlib import Path
import re
import xml.etree.ElementTree as ET

import netCDF4
import numpy as np


def namelist_entries(path: Path) -> dict[str, str]:
    entries: dict[str, str] = {}
    for line in path.read_text().splitlines():
        text = line.split("!", 1)[0].strip()
        if not text or text.startswith("&") or text == "/":
            continue
        match = re.match(r"([A-Za-z0-9_()]+)\s*=\s*(.*)", text)
        if match:
            entries[match.group(1).lower()] = match.group(2).strip()
    return entries


def xml_value(path: Path, key: str) -> str:
    for entry in ET.parse(path).getroot().iter("entry"):
        if entry.attrib.get("id") == key:
            return entry.attrib.get("value", "")
    raise KeyError(f"{key} missing from {path}")


def compare_netcdf(left: Path, right: Path) -> list[str]:
    differences: list[str] = []
    with netCDF4.Dataset(left) as a, netCDF4.Dataset(right) as b:
        if set(a.dimensions) != set(b.dimensions):
            differences.append("dimension names")
        for name in sorted(set(a.dimensions) & set(b.dimensions)):
            if len(a.dimensions[name]) != len(b.dimensions[name]):
                differences.append(f"dimension {name}")
        if set(a.variables) != set(b.variables):
            differences.append("variable names")
        for name in sorted(set(a.variables) & set(b.variables)):
            av = np.ma.filled(a.variables[name][:], np.nan)
            bv = np.ma.filled(b.variables[name][:], np.nan)
            if av.shape != bv.shape:
                differences.append(f"{name}:shape")
            elif av.dtype.kind in "biufc" and not np.array_equal(
                av, bv, equal_nan=True
            ):
                differences.append(name)
    return differences


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("baseline_case", type=Path)
    parser.add_argument("multicanopy_case", type=Path)
    parser.add_argument("baseline_run", type=Path)
    parser.add_argument("multicanopy_run", type=Path)
    args = parser.parse_args()

    base_nl = namelist_entries(args.baseline_case / "user_nl_elm")
    multi_nl = namelist_entries(args.multicanopy_case / "user_nl_elm")
    changed = {
        key: (base_nl.get(key), multi_nl.get(key))
        for key in sorted(set(base_nl) | set(multi_nl))
        if base_nl.get(key) != multi_nl.get(key)
    }
    expected = {
        "use_paired_bog_multicanopy": (".false.", ".true."),
    }
    for key in ["flanduse_timeseries", "fsoilordercon", "fsurdat", "paramfile"]:
        if key not in changed:
            continue
        left_name = Path(changed[key][0].strip("'\"")).name
        right_name = Path(changed[key][1].strip("'\"")).name
        if left_name == right_name:
            del changed[key]
    if changed != expected:
        raise SystemExit(f"Unexpected user_nl_elm differences: {changed}")
    print("USER_NL_ALLOWLIST=PASS")

    xml_keys = [
        "RUN_STARTDATE",
        "STOP_OPTION",
        "STOP_N",
        "REST_OPTION",
        "REST_N",
        "CONTINUE_RUN",
        "ATM_NCPL",
        "LND_NCPL",
        "ELM_BLDNML_OPTS",
    ]
    for key in xml_keys:
        a = xml_value(args.baseline_case / "env_run.xml", key)
        b = xml_value(args.multicanopy_case / "env_run.xml", key)
        if a != b:
            raise SystemExit(f"XML mismatch for {key}: {a!r} != {b!r}")
        print(f"{key}={a}")
    print("XML_MATCH=PASS")

    for name in [
        "domain.nc",
        "surfdata.nc",
        "surfdata.pftdyn.nc",
        "clm_params.nc",
        "CNP_parameters.nc",
    ]:
        differences = compare_netcdf(args.baseline_run / name, args.multicanopy_run / name)
        if differences:
            raise SystemExit(f"{name} differs: {differences[:20]}")
        print(f"{name}=ARRAY_IDENTICAL")
    print("INPUT_ARRAYS_MATCH=PASS")


if __name__ == "__main__":
    main()

