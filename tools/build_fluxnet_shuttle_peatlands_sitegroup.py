#!/usr/bin/env python3
"""Derive the WET sitegroup using the 22-PFT ELM-Peatlands-Microbe ordering.

Fractions other than the three existing Peatlands site mappings are provisional
vegetation proxies. They are recorded in the output catalogue for review.
"""

import argparse
import csv
from pathlib import Path


# PFT indices in clm_params_Peatlands_Microbe_20260924.nc:
# 3 peatland evergreen boreal tree, 5 peatland deciduous needleleaf tree,
# 6 tropical evergreen tree, 9 temperate deciduous tree, 14 peatland shrub,
# 15 arctic grass, 17 C4 grass, 18 moss, 19 sedge.
SITE_SPECIFIC = {
    "CA-ARB": ({3: 30, 14: 30, 18: 30, 19: 10}, "bog", "Peatlands_pftdata", "site-specific"),
    "CA-ARF": ({5: 30, 14: 30, 18: 30, 19: 10}, "fen", "Peatlands_pftdata", "site-specific"),
    "CA-Mer": ({14: 50, 18: 50}, "bog", "Peatlands_pftdata", "site-specific"),
    "US-MBP": ({14: 50, 18: 50}, "peatland", "USFS Marcell vegetation description", "medium"),
    "US-ALQ": ({14: 25, 19: 75}, "fen", "named wetland; shrub-sedge proxy", "low"),
    "US-Los": ({14: 50, 19: 50}, "fen", "Lost Creek shrub-sedge wetland description", "medium"),
    "PE-QFR": ({6: 100}, "wet forest", "tropical forest; no peatland tree analogue", "low"),
    "US-NC4": ({9: 100}, "wet forest", "Alligator River hardwood swamp proxy", "low"),
}

TEMPLATES = (
    ({14: 50, 18: 50}, "bog", "name-based shrub-moss proxy", "low",
     {"CA-DB2", "CA-DBB", "CA-PB1", "CA-SCB", "CL-SDP", "US-BZB", "US-BZo"}),
    ({18: 40, 19: 60}, "fen", "name-based moss-sedge proxy", "low",
     {"CA-PB2", "GL-NuF", "US-BZF"}),
    ({14: 40, 18: 30, 19: 30}, "peatland", "name-based shrub-moss-sedge proxy", "low",
     {"CA-KLP"}),
    ({17: 100}, "coastal marsh", "C4 grass proxy; no salt-marsh PFT", "low",
     {"US-EDN", "US-HB1", "US-HB4", "US-Hsm", "US-LA3", "US-StJ"}),
    ({15: 100}, "ambiguous WET", "source IGBP WET conflicts with upland name; arctic grass proxy", "low",
     {"US-YK1", "US-YK2", "US-Fo1"}),
    ({19: 100}, "herbaceous wetland", "wetland graminoid/sedge proxy", "low",
     {"US-Cms", "US-Dmg", "US-Elm", "US-Esm", "US-ICs", "US-LA2",
      "US-Myb", "US-OWC", "US-TaS", "US-Tw1", "US-Tw4", "US-xBA", "US-xTL"}),
)


def read_csv(path):
    with path.open(newline="") as handle:
        reader = csv.DictReader(handle)
        return list(reader), reader.fieldnames


def write_csv(path, fields, rows):
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def mappings():
    result = dict(SITE_SPECIFIC)
    for mix, subtype, basis, confidence, sites in TEMPLATES:
        for site in sites:
            if site in result:
                raise ValueError(f"Duplicate PFT mapping for {site}")
            result[site] = (mix, subtype, basis, confidence)
    return result


def build(source_dir, output_dir):
    source_dir, output_dir = Path(source_dir), Path(output_dir)
    catalog, catalog_fields = read_csv(source_dir / "fluxnet_shuttle_catalog.csv")
    sites, site_fields = read_csv(source_dir / "fluxnet_shuttle_sitedata.txt")
    snapshot, snapshot_fields = read_csv(source_dir / "fluxnet_shuttle_source_snapshot.csv")
    soils, soil_fields = read_csv(source_dir / "fluxnet_shuttle_soildata.txt")
    wet = {row["site_code"]: row for row in catalog if row["igbp"] == "WET"}
    rule = mappings()
    if set(wet) != set(rule):
        raise ValueError(f"Unmapped WET sites: {sorted(set(wet) - set(rule))}; "
                         f"stale mappings: {sorted(set(rule) - set(wet))}")
    output_dir.mkdir(parents=True, exist_ok=True)
    prefix = "fluxnet_shuttle_peatlands"
    write_csv(output_dir / f"{prefix}_sitedata.txt", site_fields,
              [row for row in sites if row["site_code"] in wet])
    write_csv(output_dir / f"{prefix}_soildata.txt", soil_fields,
              [row for row in soils if row["site_code"] in wet])
    write_csv(output_dir / f"{prefix}_source_snapshot.csv", snapshot_fields,
              [row for row in snapshot if row["site_id"] in wet])

    pft_fields = ["site_code"] + [field for i in range(1, 6)
                                  for field in (f"pft_f{i}", f"pft_c{i}")]
    pft_rows, audit_rows = [], []
    for site, original in wet.items():
        mix, subtype, basis, confidence = rule[site]
        if len(mix) > 5 or sum(mix.values()) != 100 or any(i < 0 or i >= 22 for i in mix):
            raise ValueError(f"Invalid 22-PFT mix for {site}: {mix}")
        pft = {"site_code": site}
        for number, (index, percent) in enumerate(sorted(mix.items()), 1):
            pft[f"pft_f{number}"] = percent
            pft[f"pft_c{number}"] = index
        for number in range(len(mix) + 1, 6):
            pft[f"pft_f{number}"] = 0
            pft[f"pft_c{number}"] = 0
        pft_rows.append(pft)
        audit_rows.append({**original,
                           "wetland_subtype_proxy": subtype,
                           "revised_pft_mix": ";".join(f"{i}:{p}" for i, p in sorted(mix.items())),
                           "revised_pft_basis": basis,
                           "revised_pft_confidence": confidence})
    write_csv(output_dir / f"{prefix}_pftdata.txt", pft_fields, pft_rows)
    write_csv(output_dir / f"{prefix}_catalog.csv",
              catalog_fields + ["wetland_subtype_proxy", "revised_pft_mix",
                                "revised_pft_basis", "revised_pft_confidence"], audit_rows)
    return len(wet)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-dir", type=Path, default=Path(__file__).resolve().parents[1] / "inputdata/PTCLM")
    parser.add_argument("--output-dir", type=Path, default=Path(__file__).resolve().parents[1] / "inputdata/PTCLM")
    args = parser.parse_args()
    print(f"Wrote {build(args.source_dir, args.output_dir)} WET sites to {args.output_dir}")


if __name__ == "__main__":
    main()
