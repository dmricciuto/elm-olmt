#!/usr/bin/env python3
"""Verify effective settings and stage five member parameter files, without running ELM."""

from __future__ import annotations

import pickle
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import netCDF4
import numpy as np

sys.path.insert(0, "/code/elm-olmt")

PREFIX = "SPRPAIRMC_SELECTED5_AD50_PREFLIGHT_20261124"
CASE = f"{PREFIX}_US-SPR_ICB1850CNRDCTCBC_ad_spinup"
ROOT = Path("/output/paired_bog_multicanopy_selected5_ad50_preflight_20261124")
CASE_ROOT = ROOT / "e3sm_cases" / CASE
RUN_ROOT = ROOT / "e3sm_run" / CASE / "run"
SAMPLES = Path(
    "/code/elm-olmt/tests/ensemble/"
    "samples_SPRUCE_moss_phys512_lowmoss_fulltreat_20261120.txt"
)
PARAMETERS = [
    ("flnr", 14),
    ("flnr", 3),
    ("br_mr_pft", 14),
    ("br_mr_pft", 18),
    ("br_mr_pft", 3),
]


def require(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


def namelist_value(text: str, name: str) -> str:
    match = re.search(rf"^\s*{re.escape(name)}\s*=\s*([^!\n]+)", text, re.MULTILINE)
    require(match is not None, f"missing {name} in effective lnd_in")
    return match.group(1).strip().rstrip(",")


def xml_value(path: Path, name: str) -> str:
    entry = ET.parse(path).getroot().find(f".//entry[@id='{name}']")
    require(entry is not None, f"missing {name} in {path}")
    return entry.attrib["value"]


def rows() -> list[list[float]]:
    return [
        [float(value) for value in line.split()]
        for line in SAMPLES.read_text().splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    ]


def changed_variables(base: Path, member: Path) -> set[str]:
    changed: set[str] = set()
    with netCDF4.Dataset(base) as left, netCDF4.Dataset(member) as right:
        require(set(left.variables) == set(right.variables), "member variable inventory changed")
        for name in left.variables:
            a = np.ma.asarray(left[name][:])
            b = np.ma.asarray(right[name][:])
            if a.shape != b.shape or not np.array_equal(a, b):
                changed.add(name)
    return changed


def main() -> None:
    pkl = CASE_ROOT / f"{CASE}.pkl"
    require(pkl.is_file(), f"missing case pickle {pkl}")
    with pkl.open("rb") as stream:
        case = pickle.load(stream)

    case.dobuild = False
    case.build_case(clean=False)
    lnd_in = (CASE_ROOT / "CaseDocs/lnd_in").read_text()
    require(case.run_n == 50, f"run_n={case.run_n}, expected 50")
    require(xml_value(CASE_ROOT / "env_run.xml", "STOP_N") == "50", "STOP_N mismatch")
    require(xml_value(CASE_ROOT / "env_run.xml", "REST_N") == "50", "REST_N mismatch")
    require(case.xmlquery("ATM_NCPL").strip() == "24", "ATM_NCPL mismatch")
    require(case.xmlquery("LND_NCPL").strip() == "24", "LND_NCPL mismatch")
    require(namelist_value(lnd_in, "spinup_state") == "1", "not accelerated spinup")
    require(namelist_value(lnd_in, "use_paired_bog_multicanopy") == ".true.", "multicanopy off")
    require(namelist_value(lnd_in, "use_moss_understory") == ".true.", "moss understory off")
    require(namelist_value(lnd_in, "suplnitro") == "'NONE'", "unexpected supplemental N")
    require(namelist_value(lnd_in, "suplphos") == "'ALL'", "accelerated supplemental P mismatch")
    require("dtime = 3600" in lnd_in, "hourly ELM timestep missing")
    require(namelist_value(lnd_in, "finidat") in {"''", "' '"}, "preflight should be a cold start")

    samples = rows()
    require(len(samples) == 5, f"expected five sample rows, found {len(samples)}")
    base = RUN_ROOT / "clm_params.nc"
    require(base.is_file(), f"missing base parameter file {base}")

    for member, expected in enumerate(samples, start=1):
        case.ensemble_copy(member, clean=True)
        member_root = Path(case.rundir_UQ) / f"g{member:05d}"
        parameter = member_root / f"clm_params_{member:05d}.nc"
        require(parameter.is_file(), f"missing member parameter file {parameter}")
        with netCDF4.Dataset(parameter) as dataset:
            actual = [float(dataset[name][pft]) for name, pft in PARAMETERS]
        np.testing.assert_allclose(actual, expected, rtol=1.0e-13, atol=1.0e-18)
        changed = changed_variables(base, parameter)
        require(changed <= {"flnr", "br_mr_pft"}, f"unexpected changed variables: {changed}")
        require(changed == {"flnr", "br_mr_pft"}, f"expected variables not changed: {changed}")
        member_lnd = (member_root / "lnd_in").read_text()
        require("spinup_state = 1" in member_lnd, f"member {member} spinup state mismatch")
        print(
            f"g{member:05d}: values={actual} changed={sorted(changed)} "
            f"parameter={parameter}"
        )

    print("PREFLIGHT=PASS; no executable or model run was launched")


if __name__ == "__main__":
    main()
