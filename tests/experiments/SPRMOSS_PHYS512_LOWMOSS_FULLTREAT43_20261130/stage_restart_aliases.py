#!/usr/bin/env python3
"""Create a new local-numbered finidat_root alias tree from the explicit TSV map.

This utility only creates directories and symlinks. It refuses an existing alias
root, verifies each source restart is beneath the assigned source ensemble and
never replaces or removes existing paths. Run on Pathfinder only after explicit
remote-write authorization and after copying the map/script into the OLMT tree.
"""
from __future__ import annotations

import argparse
import csv
from pathlib import Path
import re

EXPECTED_MEMBERS = 43
SOURCE_CASE = (
    "SPRMOSS_PHYS512_LOWMOSS_THINSNOWFIX100AD_20261130_"
    "US-SPR_ICB1850CNRDCTCBC_ad_spinup"
)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", type=Path, required=True)
    parser.add_argument("--alias-root", type=Path, required=True)
    parser.add_argument("--map", dest="mapping", type=Path, required=True)
    args = parser.parse_args()

    source_root = args.source_root.resolve(strict=True)
    alias_root = args.alias_root.absolute()
    mapping = args.mapping.resolve(strict=True)
    expected_source_root = Path(
        "/scratch/hpcl-cli185/zdr/e3sm_run/UQ/ensembles"
    ) / SOURCE_CASE
    if source_root != expected_source_root:
        raise SystemExit(f"Unexpected source root: {source_root}")
    if alias_root.exists() or alias_root.is_symlink():
        raise SystemExit(f"Refusing existing alias root: {alias_root}")

    with mapping.open(newline="") as stream:
        rows = list(csv.DictReader(stream, delimiter="\t"))
    if len(rows) != EXPECTED_MEMBERS:
        raise SystemExit(f"Expected {EXPECTED_MEMBERS} map rows, found {len(rows)}")

    expected_local = [f"g{i:05d}" for i in range(1, EXPECTED_MEMBERS + 1)]
    local_ids = [row["local_member"] for row in rows]
    source_ids = [row["source_member"] for row in rows]
    if local_ids != expected_local:
        raise SystemExit("Map local-member order must be g00001 through g00043")
    if len(set(source_ids)) != EXPECTED_MEMBERS:
        raise SystemExit("Map source-member IDs must be unique")

    prepared: list[tuple[str, Path]] = []
    for row in rows:
        source_id = row["source_member"]
        if not re.fullmatch(r"g\d{5}", source_id):
            raise SystemExit(f"Invalid source member ID: {source_id}")
        source_path = Path(row["source_restart"])
        if source_path.resolve(strict=True).parent != (source_root / source_id).resolve(strict=True):
            raise SystemExit(f"Restart is outside expected source member {source_id}: {source_path}")
        if source_path.name != SOURCE_CASE + ".elm.r.0101-01-01-00000.nc":
            raise SystemExit(f"Unexpected restart filename: {source_path.name}")
        if not source_path.is_file() or source_path.stat().st_size == 0:
            raise SystemExit(f"Missing or empty source restart: {source_path}")
        prepared.append((row["local_member"], source_path.resolve(strict=True)))

    # mkdir() is exclusive; a pre-existing path cannot be overwritten.
    alias_root.parent.mkdir(parents=True, exist_ok=True)
    alias_root.mkdir()
    for local_id, source_path in prepared:
        member_dir = alias_root / local_id
        member_dir.mkdir()
        (member_dir / source_path.name).symlink_to(source_path)

    print(f"Created {EXPECTED_MEMBERS} restart aliases under {alias_root}")
    print("Each alias points to its existing source restart; no source files were copied or modified.")


if __name__ == "__main__":
    main()
