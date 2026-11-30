# SPRMOSS PHYS512 low-moss thin-snow AD100 ensemble audit

## Scope and provenance

Read-only audit of all 512 members under
`/scratch/hpcl-cli185/zdr/e3sm_run/UQ/ensembles/SPRMOSS_PHYS512_LOWMOSS_THINSNOWFIX100AD_20261130_US-SPR_ICB1850CNRDCTCBC_ad_spinup`.
The shared case is
`/scratch/hpcl-cli185/zdr/e3sm_cases/SPRMOSS_PHYS512_LOWMOSS_THINSNOWFIX100AD_20261130_US-SPR_ICB1850CNRDCTCBC_ad_spinup`.
The task manifest identifies source base commit
`dcc4faf5c28f19538e59456ad0a3c2296bef2c89` with validated thin-snow working-tree
changes, and executable SHA-256
`570e9c1e3c74ed074b576e4f058f90d2b30dddabeadd8357f39b585fcc8bd4da`.
The run manifest records accelerated CN spinup, `spinup_state=1`,
`suplnitro='NONE'`, `suplphos='ALL'`, `dtime=3600`, paired-bog multicanopy,
and a 0.25 tree-gap fraction. This analysis did not rebuild, alter, or launch
the case.

The sample matrix and parameter list were read directly from Pathfinder and
copied here. Their SHA-256 hashes match the remote sources:

- Samples: `1898444aa48013f765a75bcdbe545b8c6a794fd64b1e64be8a49ba117a7f6a86`
- Parameter list: `f46276fa208d7648897580274c89f5cba410e9aa6112f034a1e8acc8d20f9b66`

All **512/512** staged member-specific `clm_params_NNNNN.nc` files exactly
matched sample rows 1–512 in member order when values were read at the
parameter-list PFT indices. No filename-based indexing assumption was used.
The five raw parameter columns are `flnr` at indices 14 and 3 (fraction),
and `br_mr_pft` at indices 14, 18, and 3 (`gC/gN/s`). Bounds are in the
parameter list; it does not specify a separate transform.

## Member completeness and time window

| Audit result | Count |
|---|---:|
| Expected members | 512 |
| Terminal model-year-100 h1 snapshot **and** `0101-01-01` restart | 440 |
| Partial/failed before terminal output | 72 |
| Sample-to-member mapping verified | 512 |
| Members with usable terminal PFT TLAI and NPP | 440 |

Completeness was assigned from each member’s own history/restart files and
logs, not from the Slurm rank number. The 72 partial members have no terminal
`0101-01-01` h1 or restart. Their initial h1 files contain zero time records;
the targeted date audit is saved in `partial_history_end_dates.json`. Logs
show fatal model stops, including balance-check failures; for example,
`g00211` stops on a snow-balance error (the lead’s log audit locates it at
0092-11-05). Other failed members’ saved h1/restart files do not contain a
last modeled date. See `partial_failed_members.csv` for member-level failure
evidence and empty-history fields.

No annual years 91–100 series were available. The analysis therefore uses the
terminal annual mean only: time coordinate 0101-01-01, actual bounds
0100-01-01 through 0101-01-01, no-leap calendar, duration 31,536,000 seconds.
TLAI is a time mean in `1`; NPP is a time-mean rate in `gC/m^2/s`, annualized
by multiplying by the actual interval duration. The terminal values describe
model year 100, not a 100-year average.

## PFT and topounit handling

PFT IDs come from terminal h1 metadata: 3 evergreen tree, 5 deciduous tree,
14 shrub, and 18 moss overlay. Vascular PFT values use `pfts1d_wtcol` for
within-topounit aggregation. PFT18 uses `pfts1d_bgc_wtcol`: in the bogs it is
biologically active while its physical `pfts1d_active` and `wtcol` are zero.
Each bog mean renormalizes the actual h1 topounit weights over bog topos 2 and
3, excluding fen topo 1. The resulting normalized weights are approximately
0.34 hollow and 0.66 hummock. Fen remains in the separate diagnostic.

The member surface metadata gives `TopounitIsBog=[0,1,1]`,
`TopounitAveElv=[464.95,465.00,465.15] m ASL`, and fractional areas
`[0.4216028,0.1966551,0.3817422]`. Thus topo 1 is fen, topo 2 is the lower
bog hollow, and topo 3 is the higher bog hummock. The extraction also records
the output-side `topo1d_wtgcell` values.

## Results

Distribution values below use the 440 usable members. Entries are
`minimum / 5th percentile / median / 95th percentile / maximum`.

| Bog-mean PFT | TLAI (1) | Annual NPP (g C m⁻² yr⁻¹) |
|---|---|---|
| Evergreen tree | 0 / 0 / 3.120 / 7.411 / 11.754 | 0 / 0 / 192.577 / 492.716 / 672.100 |
| Deciduous tree | 0.455 / 0.562 / 1.649 / 2.463 / 2.866 | 103.903 / 139.431 / 409.438 / 582.043 / 674.140 |
| Shrub | 0 / 0 / 0.924 / 4.162 / 5.443 | approximately 0 / 0 / 106.453 / 414.846 / 516.427 |
| Moss overlay | 0 / 0 / 0 / 2.020 / 2.615 | 0 / 0 / 0 / 173.871 / 284.238 |

The stated bog-mean alive rule is TLAI `>0.05` for all four PFTs: **56/440**
members pass. Bog-mean moss annual NPP falls in 96–144 for **61/440**; the
intersection is **43**. These 43 are threshold-screen candidates, not a
calibration optimum.

The topounit split changes that conclusion sharply. Counts with TLAI `>0.05`
by PFT are:

| Topounit | Evergreen | Deciduous | Shrub | Moss overlay | All four alive |
|---|---:|---:|---:|---:|---:|
| Hollow (n=440) | 235 | 231 | 204 | 103 | **0** |
| Hummock (n=440) | 242 | 440 | 238 | 119 | **57** |

All **56** bog-mean all-four-alive members fail the hollow all-four check;
none is fully viable across both bog topounits. The stricter both-topounit
all-four-alive count is **0**, and consequently the strict alive-plus-moss-
target count is also **0**. Fen contains active moss-overlay diagnostics but
no active evergreen, deciduous, or shrub PFT records; fen moss median TLAI is
2.906 and median annual NPP is 377.323 g C m⁻² yr⁻¹.

Among the 56 bog-mean viable members, parameter medians shift from the sampled
prior as follows (shift is in prior standard deviations): `flnr_pft14`
0.08858 → 0.11337 (+0.83 SD); `flnr_pft3` 0.09827 → 0.12111 (+0.80 SD);
`br_mr_pft_pft14` 4.142e-6 → 3.481e-6 (-0.55 SD);
`br_mr_pft_pft18` 1.651e-6 → 1.079e-6 (-1.16 SD); and
`br_mr_pft_pft3` 4.301e-6 → 3.383e-6 (-0.74 SD). The 43-member moss-target
intersection has similar tendencies; full prior and cohort statistics are in
`parameter_tendencies.csv`.

## Artifacts and reproduction

- `extract_pathfinder.py`: full read-only direct Pathfinder inventory,
  sample mapping, and terminal metrics extraction.
- `extract_partial_dates.py`: targeted read of only nonterminal members’ h1
  histories for final time-bound inventory.
- `pathfinder_extraction.json`, `partial_history_end_dates.json`: raw remote
  extraction outputs.
- `analyze.py`: local metrics, status, summary, candidate, and figure builder.
- `member_status_metrics.csv`: one row per expected member, including staged
  parameters, mapping, terminal status, error evidence, and metrics.
- `partial_failed_members.csv`, `status_counts.csv`, `analysis_counts.json`.
- `distribution_summary.csv`, `parameter_tendencies.csv`.
- `candidate_members.txt`: all 43 bog-mean threshold candidates;
  `strict_topounit_candidates.txt`: none.
- `bog_mean_pft_distributions.png` / `.pdf` and
  `topounit_resolved_diagnostics.png` / `.pdf`.
- `samples_from_pathfinder.txt`, `parameter_list_from_pathfinder.txt`:
  direct source copies used for the mapping audit.

Rebuild local tables/figures with `python3 analyze.py` in this directory after
the two extraction JSON files are present. The remote scripts read only the
assigned ensemble and staged sample/parameter files. All artifacts were
written only to this analysis directory.

## Limitations

This is a terminal-year screen, not a terminal-decadal mean or observational
calibration score. Seventy-two incomplete members lack saved history records
after the initial empty h1 file and lack terminal restarts, so they have no
usable PFT metrics. The topounit-resolved viability screen shows that bog
averaging can hide a hollow failure; the 43 bog-mean threshold candidates do
not satisfy viability in both hummock and hollow. The run’s shared executable
and case provenance are taken from the supplied experiment manifest; this
analysis did not independently hash every member’s inputs or re-open every
effective namelist. No mechanism or calibration decision is inferred.
