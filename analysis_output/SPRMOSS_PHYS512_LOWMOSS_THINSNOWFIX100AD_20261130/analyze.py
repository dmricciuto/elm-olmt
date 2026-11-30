#!/usr/bin/env python3
"""Summarize direct Pathfinder extraction and create ensemble diagnostics."""
import csv
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

OUT = Path(__file__).resolve().parent
RAW = OUT / "pathfinder_extraction.json"
EXPECTED = 512
PFTS = ["evergreen_tree", "deciduous_tree", "shrub", "moss_overlay"]
LABELS = ["Evergreen tree", "Deciduous tree", "Shrub", "Moss overlay"]
PARAMS = ["flnr_pft14", "flnr_pft3", "br_mr_pft_pft14", "br_mr_pft_pft18", "br_mr_pft_pft3"]


def get(metric, field):
    v = metric.get(field)
    return np.nan if v is None else float(v)


def write_csv(path, rows):
    fields = list(rows[0]) if rows else []
    with path.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)


raw = json.loads(RAW.read_text())
members = raw["members"]
if len(members) != EXPECTED:
    raise RuntimeError(f"expected 512 members in extraction, got {len(members)}")
specs = raw["parameter_specs"]
param_names = [f"{x['name']}_pft{x['pft_index']}" for x in specs]
partial_dates = {x["member"]: x for x in json.loads((OUT / "partial_history_end_dates.json").read_text())}
rows = []
for m in members:
    r = {
        "member": m["member"], "member_number": m["member_number"],
        "status": m["status"], "terminal_h1": m["terminal_h1"],
        "terminal_restart": m["terminal_restart"], "year1_h1": m["year1_h1"],
        "last_history_filename": m.get("last_history_filename", ""),
        "last_restart_filename": m["last_restart_filename"],
        "last_history_time": m.get("metrics", {}).get("time_coordinate", "") or partial_dates.get(m["member"], {}).get("last_history_time", ""),
        "last_time_bounds_start": m.get("metrics", {}).get("time_bounds_start", "") or partial_dates.get(m["member"], {}).get("last_time_bounds_start", ""),
        "last_time_bounds_end": m.get("metrics", {}).get("time_bounds_end", "") or partial_dates.get(m["member"], {}).get("last_time_bounds_end", ""),
        "history_time_records": m.get("metrics", {}).get("time_coordinate", "") and 1 or partial_dates.get(m["member"], {}).get("history_time_records", 0),
        "history_read_error": partial_dates.get(m["member"], {}).get("history_read_error", ""),
        "parameter_file": m.get("parameter_file", ""),
        "parameter_file_exists": m["parameter_file_exists"],
        "sample_row_match": m.get("sample_row_match", ""),
        "sample_mapping_verified": m.get("sample_mapping_verified", False),
        "fatal_log_count": len(m["fatal_log_lines"]),
        "fatal_log_evidence": " | ".join(x["text"] for x in m["fatal_log_lines"]),
        "history_error": m["history_error"], "mapping_error": m["mapping_error"],
    }
    for name, value in zip(param_names, m.get("parameter_values", [])):
        r[name] = value
    met = m.get("metrics", {})
    r.update({k: v for k, v in met.items() if k != "pft_topounit_weights"})
    bog = [get(met, f"bog_{p}_tlai") for p in PFTS]
    npp = [get(met, f"bog_{p}_npp_gC_m2_yr") for p in PFTS]
    usable = len(met) > 0 and np.isfinite(bog + npp).all()
    alive = bool(usable and all(x > 0.05 for x in bog))
    target = bool(alive and 96.0 <= npp[3] <= 144.0)
    topo_alive = {}
    for topo, topo_name in [(2, "hollow"), (3, "hummock")]:
        values = [get(met, f"topo{topo}_{p}_tlai") for p in PFTS]
        topo_alive[topo_name] = bool(usable and all(np.isfinite(values)) and all(x > 0.05 for x in values))
    r["usable_all_four_bog_pfts"] = usable
    r["all_four_bog_pfts_alive_TLAI_gt_0p05"] = alive
    r["bog_moss_NPP_in_96_144"] = bool(usable and 96.0 <= npp[3] <= 144.0)
    r["alive_and_moss_target"] = target
    r["hollow_all_four_bog_pfts_alive_TLAI_gt_0p05"] = topo_alive["hollow"]
    r["hummock_all_four_bog_pfts_alive_TLAI_gt_0p05"] = topo_alive["hummock"]
    r["both_topounits_all_four_alive"] = bool(topo_alive["hollow"] and topo_alive["hummock"])
    r["strict_topounit_alive_and_moss_target"] = bool(r["both_topounits_all_four_alive"] and r["bog_moss_NPP_in_96_144"])
    rows.append(r)

write_csv(OUT / "member_status_metrics.csv", rows)
fail_rows = [
    {"member": r["member"], "status": r["status"],
     "last_history_filename": r["last_history_filename"],
     "last_restart_filename": r["last_restart_filename"],
     "last_history_time": r["last_history_time"],
     "last_time_bounds_start": r["last_time_bounds_start"],
     "last_time_bounds_end": r["last_time_bounds_end"],
     "history_time_records": r["history_time_records"],
     "history_read_error": r["history_read_error"],
     "terminal_h1": r["terminal_h1"], "terminal_restart": r["terminal_restart"],
     "fatal_log_count": r["fatal_log_count"], "fatal_log_evidence": r["fatal_log_evidence"],
     "history_error": r["history_error"], "mapping_error": r["mapping_error"]}
    for r in rows if r["status"] != "terminal_year_100_snapshot_and_restart"
]
write_csv(OUT / "partial_failed_members.csv", fail_rows)

# Distribution summaries for bog mean, topounit-resolved and fen metrics.
summary = []
scopes = [("bog", p, f"bog_{p}") for p in PFTS]
scopes += [(name, p, f"topo{topo}_{p}") for topo, name in [(1, "fen"), (2, "hollow"), (3, "hummock")] for p in PFTS]
for scope, pft, prefix in scopes:
    for variable, suffix, units in [("TLAI", "tlai", "1"),
                                    ("annual_NPP", "npp_gC_m2_yr", "g C m-2 yr-1")]:
        vals = np.array([get(m["metrics"], f"{prefix}_{suffix}") for m in members], dtype=float)
        ok = np.isfinite(vals)
        q = np.percentile(vals[ok], [5, 25, 50, 75, 95]) if ok.any() else [np.nan] * 5
        summary.append({"scope": scope, "pft": pft, "variable": variable, "units": units,
                        "n_usable": int(ok.sum()), "n_missing": int((~ok).sum()),
                        "min": float(np.min(vals[ok])) if ok.any() else np.nan,
                        "p05": q[0], "p25": q[1], "median": q[2], "p75": q[3], "p95": q[4],
                        "max": float(np.max(vals[ok])) if ok.any() else np.nan,
                        "n_below_0p05_if_TLAI": int(np.sum(vals[ok] <= 0.05)) if variable == "TLAI" else ""})
write_csv(OUT / "distribution_summary.csv", summary)

# Status counts and exclusion reasons.
status_rows = []
for status in sorted({r["status"] for r in rows}):
    group = [r for r in rows if r["status"] == status]
    status_rows.append({"status": status, "count": len(group),
                        "terminal_h1_count": sum(bool(r["terminal_h1"]) for r in group),
                        "terminal_restart_count": sum(bool(r["terminal_restart"]) for r in group),
                        "fatal_log_count_members": sum(r["fatal_log_count"] > 0 for r in group),
                        "usable_metrics_count": sum(bool(r["usable_all_four_bog_pfts"]) for r in group)})
write_csv(OUT / "status_counts.csv", status_rows)

# Viable/target parameter tendencies versus the complete supplied prior matrix.
parameter_rows = []
for name in param_names:
    prior = np.array([r[name] for r in rows if np.isfinite(float(r[name]))], dtype=float)
    for cohort, pred in [("all_members_prior", lambda r: True),
                         ("all_four_bog_pfts_alive", lambda r: r["all_four_bog_pfts_alive_TLAI_gt_0p05"]),
                         ("alive_and_moss_target", lambda r: r["alive_and_moss_target"])]:
        vals = np.array([float(r[name]) for r in rows if pred(r) and np.isfinite(float(r[name]))], dtype=float)
        parameter_rows.append({"parameter": name, "cohort": cohort, "n": len(vals),
                               "prior_median": float(np.median(prior)),
                               "prior_mean": float(np.mean(prior)),
                               "prior_sd": float(np.std(prior, ddof=1)),
                               "cohort_median": float(np.median(vals)) if len(vals) else np.nan,
                               "cohort_mean": float(np.mean(vals)) if len(vals) else np.nan,
                               "cohort_sd": float(np.std(vals, ddof=1)) if len(vals) > 1 else np.nan,
                               "prior_p05": float(np.percentile(prior, 5)),
                               "prior_p95": float(np.percentile(prior, 95)),
                               "median_shift_over_prior_sd": ((float(np.median(vals)) - float(np.mean(prior))) / float(np.std(prior, ddof=1))) if len(vals) and np.std(prior, ddof=1) else np.nan})
write_csv(OUT / "parameter_tendencies.csv", parameter_rows)

# Candidate set is threshold-defined, not ranked by a score or selected as optimum.
candidates = [r["member"] for r in rows if r["alive_and_moss_target"]]
(OUT / "candidate_members.txt").write_text(
    "Bog-mean screening set (all four bog-mean PFTs TLAI > 0.05 and bog-mean moss annual NPP 96–144 g C m-2 yr-1). These do not satisfy a stricter all-four-PFTs-alive check in both hollow and hummock. No calibration score or optimum is computed.\n"
    + ", ".join(candidates) + "\n")
strict_candidates = [r["member"] for r in rows if r["strict_topounit_alive_and_moss_target"]]
(OUT / "strict_topounit_candidates.txt").write_text(
    "Strict screen: all four PFTs alive in both hollow and hummock, plus bog-mean moss NPP 96–144 g C m-2 yr-1.\n"
    + (", ".join(strict_candidates) if strict_candidates else "None") + "\n")

# Distribution plot: per-PFT TLAI/NPP scatter; red means all four alive;
# stars identify those red points with target-range bog-moss NPP.
colors = ["#d62728" if r["all_four_bog_pfts_alive_TLAI_gt_0p05"] else "#7f8c8d" for r in rows]
stars = [r["alive_and_moss_target"] for r in rows]
fig, axes = plt.subplots(2, 2, figsize=(12, 9))
for i, pft in enumerate(PFTS):
    ax = axes.flat[i]
    x = np.array([get(m["metrics"], f"bog_{pft}_tlai") for m in members])
    y = np.array([get(m["metrics"], f"bog_{pft}_npp_gC_m2_yr") for m in members])
    ok = np.isfinite(x) & np.isfinite(y)
    ax.scatter(x[ok], y[ok], c=np.array(colors)[ok], s=18, alpha=0.52, linewidths=0)
    mark = ok & np.array(stars)
    ax.scatter(x[mark], y[mark], marker="*", c="#f1c40f", edgecolors="#333333", linewidths=0.45, s=105, zorder=5)
    ax.axvline(0.05, color="#34495e", ls="--", lw=0.8)
    if pft == "moss_overlay":
        ax.axhspan(96, 144, color="#f1c40f", alpha=0.11)
    ax.set_title(LABELS[i]); ax.set_xlabel("Bog-mean TLAI (1)"); ax.set_ylabel("Bog-mean annual NPP (g C m$^{-2}$ yr$^{-1}$)")
    ax.grid(alpha=0.18)
fig.suptitle("Pathfinder thin-snow AD100 ensemble: terminal model-year-100 metrics\nRed: all four bog PFTs alive; stars: also bog-moss NPP 96–144")
fig.tight_layout()
fig.savefig(OUT / "bog_mean_pft_distributions.png", dpi=180)
fig.savefig(OUT / "bog_mean_pft_distributions.pdf")
plt.close(fig)

# Topounit-resolved panels expose asymmetric survival/production patterns.
fig, axes = plt.subplots(3, 4, figsize=(17, 12))
for ri, (topo, label) in enumerate([(2, "Hollow"), (3, "Hummock"), (1, "Fen diagnostic")]):
    for ci, pft in enumerate(PFTS):
        ax = axes[ri, ci]
        x = np.array([get(m["metrics"], f"topo{topo}_{pft}_tlai") for m in members])
        y = np.array([get(m["metrics"], f"topo{topo}_{pft}_npp_gC_m2_yr") for m in members])
        ok = np.isfinite(x) & np.isfinite(y)
        ax.scatter(x[ok], y[ok], c=np.array(colors)[ok], s=14, alpha=0.47, linewidths=0)
        mark = ok & np.array(stars)
        ax.scatter(x[mark], y[mark], marker="*", c="#f1c40f", edgecolors="#333333", linewidths=0.4, s=85, zorder=5)
        ax.axvline(0.05, color="#34495e", ls="--", lw=0.7)
        if pft == "moss_overlay": ax.axhspan(96, 144, color="#f1c40f", alpha=0.11)
        ax.set_title(f"{label}: {LABELS[ci]}")
        ax.set_xlabel("TLAI (1)"); ax.set_ylabel("Annual NPP (g C m$^{-2}$ yr$^{-1}$)")
        ax.grid(alpha=0.15)
fig.suptitle("Topounit-resolved terminal year 100\nColor/star markers use bog-mean viability and moss target criteria")
fig.tight_layout()
fig.savefig(OUT / "topounit_resolved_diagnostics.png", dpi=180)
fig.savefig(OUT / "topounit_resolved_diagnostics.pdf")
plt.close(fig)

# Machine-readable concise audit summary for the manifest.
complete = [r for r in rows if r["status"] == "terminal_year_100_snapshot_and_restart"]
summary_json = {
    "expected_members": EXPECTED,
    "terminal_snapshot_and_restart": len(complete),
    "terminal_history_only": sum(r["status"] == "terminal_history_without_restart" for r in rows),
    "partial_or_failed": sum(r["status"] in ["partial_before_terminal_year_100", "no_history_or_restart"] for r in rows),
    "verified_sample_mappings": sum(bool(r["sample_mapping_verified"]) for r in rows),
    "usable_terminal_metrics": sum(bool(r["usable_all_four_bog_pfts"]) for r in rows),
    "all_four_bog_pfts_alive": sum(bool(r["all_four_bog_pfts_alive_TLAI_gt_0p05"]) for r in rows),
    "alive_and_moss_target": len(candidates),
    "target_moss_npp_among_all_usable": sum(bool(r["bog_moss_NPP_in_96_144"]) for r in rows),
    "hollow_all_four_pfts_alive": sum(bool(r["hollow_all_four_bog_pfts_alive_TLAI_gt_0p05"]) for r in rows),
    "hummock_all_four_pfts_alive": sum(bool(r["hummock_all_four_bog_pfts_alive_TLAI_gt_0p05"]) for r in rows),
    "both_topounits_all_four_alive": sum(bool(r["both_topounits_all_four_alive"]) for r in rows),
    "strict_topounit_alive_and_moss_target": len(strict_candidates),
    "bog_mean_alive_but_hollow_failure": sum(bool(r["all_four_bog_pfts_alive_TLAI_gt_0p05"] and not r["hollow_all_four_bog_pfts_alive_TLAI_gt_0p05"]) for r in rows),
    "candidate_members": candidates,
}
(OUT / "analysis_counts.json").write_text(json.dumps(summary_json, indent=2) + "\n")
print(json.dumps(summary_json, indent=2))
