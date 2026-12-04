# Marcell peat water-retention measurements

Manually transcribed from D. H. Boelter (1964), "Water Storage Characteristics
of Several Peats in situ," *Soil Science Society of America Proceedings*
28(3):433-435, Table 1 (volumetric water contents) and Table 2 (bulk density).
DOI: https://doi.org/10.2136/sssaj1964.03615995002800030039x
Official scan: https://research.fs.usda.gov/download/treesearch/12913.pdf

The CSV contains only the 0-0.1 bar suction range relevant to roughly the
upper metre of water-table drawdown. Blank cells in the source table were not
interpolated. Bulk densities are the Table 2 means converted from g/cm3 to
kg/m3. Depth midpoints refer to the paper's sampled intervals (0-10, 15-25,
30-40, 50-60, 70-80, 90-100 cm), not exact sample locations.

**Important:** The reported saturated water content of live moss is 1.012,
which the paper attributes to experimental error. Keep this original value in
the CSV; the comparison fit excludes the zero-suction observations rather than
forcing that value to be physically meaningful. The paper names a bog
within the Marcell Experimental Forest but does not identify it as SPRUCE S1.
These data are therefore a regional prior, not an S1 calibration target.

The data are retention measurements, not measured profile-specific yield.

## Offline comparison against SPRUCE member 245

Reproduce with `python tools/compare_marcell_retention.py --member-dir
tmp/member245_hydrology_20261029` from the `elm-olmt` root. The script writes
plots and `fit_scores.csv` to `tmp/marcell_retention_20261029` by default.
It uses the shifted Clapp–Hornberger equilibrium retention curve, compares
nonzero-suction volumetric water contents in the six sampled horizons, and
keeps the Boelter bulk densities fixed. It does **not** calibrate saturated
conductivity or change ELM source/parameter files. The plotted specific-yield
curves are derivatives of an idealized equilibrium whole-column water store,
using member 245's density profile for every formulation; they are not
observed specific yield or a full Richards-equation simulation.

The two global JULES scales fitted to these retention points are
`peat_jules_sucsat_scale = 1.837` and `peat_jules_b_scale = 0.845`, compared
with member 245's 2.115 and 1.446. The in-sample volumetric-water-content
RMSE improves from 0.137 to 0.054 m3/m3. These are diagnostic fits, not a
recommended model update: the near-surface live-moss horizon and deep
herbaceous horizons remain different materials even at similar density, and
the data do not constrain hydraulic conductivity or hysteresis.

For comparison, the existing non-JULES bog-organic branch assumes saturated
porosity decreases linearly from 0.93 to 0.83, retention exponent `b`
increases from 2.7 to 12, and air-entry suction changes from 10.3 to 10.1 mm
over `peat_zsapric_depth = 0.40 m` (then holds). Its RMSE is 0.163 m3/m3.
An *offline* four-endpoint refit of the same depth-linear structure reduces
that to 0.098 m3/m3, but pushes surface `b` and suction to the lower fitting
bounds (1 and 1 mm); those endpoints are not currently exposed as independent
ELM parameters. This is evidence against using that refit as a physical
calibration without additional measurements or a different retention law.

With `--exclude-live-moss --output-dir tmp/marcell_retention_no_live_moss_20261029`,
the script refits only the 20–95 cm horizons. The fitted ELM depth-linear
endpoints are `b = 1.0 -> 8.421` and suction `1.0 -> 119.24 mm` from surface
to 40 cm; its RMSE is 0.109 m3/m3 versus 0.156 for the original ELM profile.
Both surface parameters again hit the lower bounds despite removing live moss,
indicating that the 20-cm undecomposed horizon is still not captured well by
one depth-linear curve. The JULES global refit is suction scale 1.794 and
`b` scale 0.911 (RMSE 0.056, versus 0.103 for member 245's scales). These
RMSEs are evaluated on the reduced dataset, so compare them only within this
experiment, not directly with the all-horizon RMSEs above.
