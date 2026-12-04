#!/usr/bin/env python3
"""Refresh unique setup-only namelists and verify the five selected members.

Run inside elmv3 with the OLMT checkout mounted at /code, inputdata at
/inputdata, and the local output volume at /output. This script sets each
preflight pickle's dobuild flag to False before refreshing namelists; it never
builds, submits, or starts an ELM executable.
"""
from __future__ import annotations

import hashlib
import pickle
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np
from netCDF4 import Dataset

sys.path.insert(0, "/code/elm-olmt")

ROOT = Path("/code/elm-olmt")
EXP = ROOT / "tests/experiments/SPRMOSS_LOWMOSS_SELECTED5_FULL_20261120"
PARAM_ROOT = EXP / "pathfinder_member_params"
RESTART_ROOT = EXP / "selected_restarts"
SOURCE_SAMPLES = ROOT / "tests/ensemble/samples_SPRUCE_moss_phys512_lowmoss_20261112.txt"
SUBSET_SAMPLES = ROOT / "tests/ensemble/samples_SPRUCE_moss_phys512_lowmoss_fulltreat_20261120.txt"
PREFIX = "SPRMOSS_PHYS5_LOWMOSS_FULLTREAT_PREFLIGHT_DOCKER_20261120"
CASE_ROOT = Path("/output/e3sm_cases")
RUN_ROOT = Path("/output/e3sm_run")
SOURCE_IDS = [140, 306, 387, 438, 494]
TREATMENTS = {
    "TAMB": "plot07",
    "T0.00": "plot06",
    "T2.25": "plot20",
    "T4.50": "plot13",
    "T6.75": "plot08",
    "T9.00": "plot17",
}
EXPECTED_PARAMETERS = [
    ("flnr", 14),
    ("flnr", 3),
    ("br_mr_pft", 14),
    ("br_mr_pft", 18),
    ("br_mr_pft", 3),
]


def require(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


def sample_rows(path: Path) -> list[str]:
    return [
        line.strip()
        for line in path.read_text().splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    ]


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def read_case(case_name: str):
    pkl = CASE_ROOT / case_name / f"{case_name}.pkl"
    require(pkl.is_file(), f"missing setup-only case pickle: {pkl}")
    with pkl.open("rb") as stream:
        return pickle.load(stream)


def namelist_value(text: str, variable: str) -> str:
    match = re.search(rf"^\s*{re.escape(variable)}\s*=\s*([^!\n]+)", text, re.MULTILINE)
    require(match is not None, f"missing {variable} in effective lnd_in")
    return match.group(1).strip().rstrip(",")


def env_value(case_name: str, variable: str) -> str:
    root = ET.parse(CASE_ROOT / case_name / "env_run.xml").getroot()
    entry = root.find(f".//entry[@id='{variable}']")
    require(entry is not None, f"missing {variable} in {case_name}/env_run.xml")
    return entry.attrib["value"]


def compare_parameter_files(actual_path: Path, expected_path: Path) -> tuple[str, list[str]]:
    differing: list[str] = []
    with Dataset(actual_path) as actual, Dataset(expected_path) as expected:
        actual_names = set(actual.variables)
        expected_names = set(expected.variables)
        if actual_names != expected_names:
            differing.append(
                f"variable names actual-only={sorted(actual_names-expected_names)} "
                f"expected-only={sorted(expected_names-actual_names)}"
            )
        for name in sorted(actual_names & expected_names):
            a = np.ma.asarray(actual.variables[name][:])
            b = np.ma.asarray(expected.variables[name][:])
            if a.shape != b.shape or not np.array_equal(a, b):
                differing.append(name)
    return sha256(actual_path), differing


def main() -> None:
    original = sample_rows(SOURCE_SAMPLES)
    selected = sample_rows(SUBSET_SAMPLES)
    require(len(original) == 512, f"expected 512 source rows, got {len(original)}")
    require(selected == [original[i - 1] for i in SOURCE_IDS], "subset rows differ from original sample IDs")
    require(all(len(row.split()) == len(EXPECTED_PARAMETERS) for row in selected), "sample row has wrong field count")

    transient = f"{PREFIX}_US-SPR_ICB20TRCNPRDCTCBC"
    case_names = [transient] + [transient + "_" + name for name in TREATMENTS]
    cases = {name: read_case(name) for name in case_names}

    # Setup-only does not refresh CIME's final namelist preview. Force only the
    # non-build preview path for the unique preflight cases.
    for name, case in cases.items():
        require(case.noslurm, f"preflight unexpectedly has scheduler mode enabled: {name}")
        case.dobuild = False
        case.build_case(clean=False)
        lnd_path = CASE_ROOT / name / "CaseDocs/lnd_in"
        require(lnd_path.is_file(), f"missing effective CaseDocs/lnd_in: {lnd_path}")

    for name, case in cases.items():
        require(case.xmlquery("ATM_NCPL").strip() == "24", f"ATM_NCPL mismatch in {name}")
        require(case.xmlquery("LND_NCPL").strip() == "24", f"LND_NCPL mismatch in {name}")
        run = RUN_ROOT / name / "run"
        lnd = (CASE_ROOT / name / "CaseDocs/lnd_in").read_text()
        require("dtime = 3600" in lnd, f"hourly dtime missing in {name}")
        require("spinup_state = 0" in lnd, f"transient spinup_state mismatch in {name}")
        require("suplphos = 'NONE'" in lnd, f"supplemental P mismatch in {name}")
        require((run / "domain.nc").is_file() and (run / "surfdata.nc").is_file(), f"missing generated surface/domain in {name}")
        require((run / "surfdata.pftdyn.nc").is_file(), f"missing generated dynamic PFT data in {name}")
        print(f"CASE {name}: ATM_NCPL=24 LND_NCPL=24 dtime=3600 spinup_state=0 suplphos=NONE")

    transient_case = cases[transient]
    require(int(transient_case.startyear) == 1850, f"transient model start year is {transient_case.startyear}")
    require(int(transient_case.run_n) == 165, f"transient run_n is {transient_case.run_n}")
    require(transient_case.finidat_root.endswith("/selected_restarts"), "transient restart root mismatch")
    require(env_value(transient, "RUN_STARTDATE") == "1850-01-01", "transient CIME start date mismatch")
    require(int(env_value(transient, "STOP_N")) == 165, "transient CIME STOP_N mismatch")

    # Create the same isolated member namelist/parameter copies that OLMT's
    # ensemble manager will use, but do not invoke manage_ensemble or ELM.
    for member, source_id in enumerate(SOURCE_IDS, start=1):
        restart_dir = RESTART_ROOT / f"g{member:05d}"
        restart_files = sorted(restart_dir.glob("*.elm.r.0201-01-01-00000.nc"))
        require(len(restart_files) == 1, f"expected one terminal restart in {restart_dir}")
        with Dataset(restart_files[0]) as restart:
            require(len(restart.variables) > 0, f"restart has no readable variables: {restart_files[0]}")

        for name, case in cases.items():
            case.ensemble_copy(member, clean=True)
            ensemble_dir = Path(case.rundir_UQ) / f"g{member:05d}"
            lnd_member = (ensemble_dir / "lnd_in").read_text()
            if name == transient:
                expected_restart_fragment = f"selected_restarts/g{member:05d}/"
                require(expected_restart_fragment in lnd_member, f"wrong transient restart mapping for g{member:05d}")
            else:
                require(f"/UQ/ensembles/{transient}/g{member:05d}/" in lnd_member,
                        f"wrong treatment predecessor restart mapping in {name}/g{member:05d}")
                if name.endswith(("_T2.25", "_T4.50", "_T6.75", "_T9.00")):
                    reference_case = transient + "_T0.00"
                    expected_reference = (
                        f"/UQ/ensembles/{reference_case}/g{member:05d}/soil_temperature_reference.nc"
                    )
                    require(expected_reference in lnd_member,
                            f"wrong T0.00 controller reference mapping in {name}/g{member:05d}")

            member_parameter = ensemble_dir / f"clm_params_{member:05d}.nc"
            staged_parameter = PARAM_ROOT / f"g{source_id:05d}_clm_params.nc"
            require(member_parameter.is_file(), f"missing generated member parameter: {member_parameter}")
            require(staged_parameter.is_file(), f"missing staged source parameter: {staged_parameter}")
            generated_hash, differences = compare_parameter_files(member_parameter, staged_parameter)
            require(not differences, f"parameter mismatch {name}/g{member:05d} vs source g{source_id:05d}: {differences[:12]}")
            with Dataset(member_parameter) as parameter:
                actual = np.asarray([float(parameter[var][pft]) for var, pft in EXPECTED_PARAMETERS])
            expected = np.asarray([float(value) for value in selected[member - 1].split()])
            np.testing.assert_allclose(actual, expected, rtol=1e-13, atol=1e-18)
            print(f"MEMBER {name}/g{member:05d} source=g{source_id:05d} restart={restart_files[0].name} param_sha256={generated_hash}")

    for treatment, plot in TREATMENTS.items():
        case = cases[transient + "_" + treatment]
        require(case.run_n == 9, f"wrong run_n for {treatment}: {case.run_n}")
        require(env_value(case.casename, "RUN_STARTDATE") == "2015-01-01", f"wrong CIME start date for {treatment}")
        require(int(env_value(case.casename, "STOP_N")) == 9, f"wrong CIME STOP_N for {treatment}")
        require(str(case.metdir).endswith("/" + plot), f"wrong forcing path for {treatment}: {case.metdir}")
        lnd = (CASE_ROOT / case.casename / "CaseDocs/lnd_in").read_text()
        require("hist_nhtfrq" in lnd and "-24" in lnd, f"daily diagnostic history tape missing for {treatment}")
        require("hist_mfilt" in lnd and "365" in lnd, f"daily diagnostic history grouping missing for {treatment}")
        if treatment in ("T2.25", "T4.50", "T6.75", "T9.00"):
            require("use_deep_soil_heating = .true." in lnd, f"soil heating not enabled for {treatment}")
            require("soil_heating_reference_file" in lnd, f"reference file not assigned for {treatment}")
            require("soil_heating_reference_history_tape" not in lnd,
                    f"warmed treatment unexpectedly owns the controller history tape: {treatment}")
            offset = treatment.removeprefix("T")
            offset_match = re.search(r"soil_heating_target_offset\s*=\s*([0-9.]+)", lnd)
            require(offset_match is not None and float(offset_match.group(1)) == float(offset),
                    f"wrong heating offset in {treatment}: {offset_match.group(1) if offset_match else 'missing'}")
            require("soil_heating_model_year_align = 2015" in lnd,
                    f"wrong heating controller year alignment in {treatment}")
        if treatment == "T0.00":
            require("TSOI_HEATING_CONTROL" in lnd, "T0.00 reference history stream not present")
            require("hist_mfilt(3) = 8760" in lnd, "T0.00 controller tape mfilt mismatch")
            require("hist_nhtfrq(3) = -1" in lnd, "T0.00 controller tape frequency mismatch")
            require("soil_heating_start_ymd = 20150815" in lnd, "T0.00 controller start date mismatch")
        print(f"TREATMENT {treatment}: years={case.startyear}-{int(case.startyear)+case.run_n-1} forcing={plot}")

    print("PREFLIGHT=PASS; no executable build, model launch, or job submission performed")


if __name__ == "__main__":
    main()
