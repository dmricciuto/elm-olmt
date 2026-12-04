# FLUXNET Shuttle inputs for OLMT

## Metadata-only sitegroup

`fluxnet_shuttle` is an OLMT sitegroup built from a Shuttle `listall`
catalogue. The 2026-10-28 catalogue includes 246 sites in North and South
America with at least five calendar years between the first and last available
years: 241 AmeriFlux and 5 ICOS sites. AmeriFlux's published-year list confirms
the count for its sites; for the five ICOS sites, the count is the Shuttle
catalogue's first-to-last span. This step does **not** download flux or
meteorological products.

The installed files are under the sibling `inputdata/lnd/clm2/PTCLM/`.
Versioned copies are in this repository's `inputdata/PTCLM/` directory;
copy them into the model inputdata tree when setting up a new environment:

```bash
cp inputdata/PTCLM/fluxnet_shuttle_* ../inputdata/lnd/clm2/PTCLM/
```

The files are:

- `fluxnet_shuttle_sitedata.txt`: coordinates, elevation, and available years.
- `fluxnet_shuttle_pftdata.txt`: 17-PFT ELM fractions, using existing OLMT
  site-specific mappings where suitable and approximate IGBP translations
  elsewhere.
- `fluxnet_shuttle_soildata.txt`: seven sites with usable local soil texture.
  Other sites have no soil row, so OLMT retains texture from its gridded
  surface data.
- `fluxnet_shuttle_catalog.csv`: per-site provenance, PFT confidence,
  elevation source, soil source, and year-count basis.
- `fluxnet_shuttle_source_snapshot.csv`: selected source catalogue fields,
  with no contact details.

AmeriFlux elevations come from its site metadata API; four ICOS elevations
come from their station pages. Seven sites lacking a reported elevation use
OpenTopoData Mapzen terrain estimates, identified in the catalogue. The
Shuttle catalogue supplies IGBP class but no soil texture. The IGBP mapping
is a starting point, especially for wetlands, savannas, croplands, and C3/C4
grass mixtures. Review low-confidence PFTs before site-level interpretation.
For US-MOz, the selected local AmeriFlux soil texture conflicts with the older
Fluxnet2015 value; the catalogue records that conflict.

To rebuild the sitegroup after creating a fresh `fluxnet-shuttle listall`
snapshot, run from `elm-olmt`:

```bash
../.venv-fluxnet-shuttle/bin/python tools/build_fluxnet_shuttle_sitegroup.py \
  --snapshot /path/to/fluxnet_shuttle_snapshot_YYYYMMDDTHHMMSS.csv \
  --ptclm ../inputdata/lnd/clm2/PTCLM
```

Use `sitegroup = fluxnet_shuttle` in an OLMT site config to select these sites
and enable Shuttle forcing automatically. Building the catalogue does not
create forcing files for all sites; those are prepared individually when needed.

## Wetland subset with ELM-Peatlands-Microbe PFTs

`fluxnet_shuttle_peatlands` contains all 41 sites labelled `WET` in this
catalogue (40 AmeriFlux and one ICOS). The name is an OLMT sitegroup name:
it includes marshes and a wetland forest that are not necessarily peatlands.
Its site metadata and available years are copied from `fluxnet_shuttle`.
The PFT file uses the 22-PFT order in
`parameter_files/clm_params_Peatlands_Microbe_20260924.nc`: peatland boreal
tree PFTs 3 and 5, peatland shrub 14, moss 18, and sedge 19 where suitable.
The existing Peatlands mappings for CA-ARB, CA-ARF, and CA-Mer are retained.
US-MBP uses a provisional 50% peatland shrub / 50% moss mixture, consistent
with the [US Forest Service description of Sphagnum and ericaceous shrubs](https://research.fs.usda.gov/nrs/forestsandranges/locations/marcell).
For other sites, name-based bog, fen, marsh, and forest proxies are recorded
with their confidence in `fluxnet_shuttle_peatlands_catalog.csv`; these are
starting estimates, not measured vegetation fractions. Coastal salt marshes
use a C4 grass proxy because this parameter file has no salt-marsh PFT.

To rebuild the subset after updating the parent catalogue and install it:

```bash
python3 tools/build_fluxnet_shuttle_peatlands_sitegroup.py
cp inputdata/PTCLM/fluxnet_shuttle_peatlands_* ../inputdata/lnd/clm2/PTCLM/
```

For a site run, set `sitegroup = fluxnet_shuttle_peatlands`, select an explicit
site such as `US-MBP`, and use the ELM-Peatlands-Microbe parameter file with
`maxpatch_pft = 22`. The new group enables Shuttle forcing automatically for
AmeriFlux sites. GL-NuF is retained in the metadata-only subset, but the
current OLMT Shuttle converter accepts only AmeriFlux products and cannot
prepare GL-NuF forcing yet; set `[fluxnet_shuttle] enabled = false` and supply
other forcing to use that site. The surface upgrade expands natural-PFT and
phenology dimensions to 22. Site simulations other than SPRUCE default to two
connected bog topounits: 50% hollow and 50% hummock, 0.15 m relief, 3 m peat
below the hollow, and a 1 m lateral connection. Both topounits are flagged as
bog, and the hummock drains toward the hollow. These are provisional model
assumptions, not measured site geometry. `use_humhol` is enabled by default for
this sitegroup; setting it to `.false.` explicitly disables the two-bog setup.
The soil-data file has no site rows, so OLMT retains gridded soil texture.

Override the provisional geometry in the site `.cfg` as needed:

```ini
[peatland_topounits]
hollow_fraction = 0.5
relief_m = 0.15
peat_depth_m = 3.0
lateral_distance_m = 1.0
drainage_outlet_depth_m = 0.4
till_ksat_mm_per_day = 0.1
```

Peat depth is measured from the hollow surface to a shared peat/till
interface, so the hummock peat depth is `peat_depth_m + relief_m`. The
drainage outlet depth and till conductivity are also provisional. The
`[surface_data]` section can still override individual surface variables.

## Forcing and observations for an individual site

`tools/fluxnet_shuttle_to_olmt.py` discovers one AmeriFlux product through the
official [FLUXNET Shuttle](https://github.com/fluxnet/shuttle), downloads its
ZIP, and writes the ELM cpl-bypass forcing and monthly calibration observations.
The source ZIP and a `provenance.json` with the product citation and SHA-256
stay beside the converted files. Each run downloads into a temporary directory,
compares the ZIP SHA-256 with saved site versions, and discards the download
when unchanged. Changed products get a new dated directory; older versions
remain intact.
The US-MMS Shuttle archive contains CSV tables and no NetCDF forcing file.

Use a Python environment with the dependencies below. OLMT loads the bundled
official Shuttle source from `vendor/fluxnet_shuttle/src` when Shuttle is not
already installed; users do not need to set `PYTHONPATH` or clone the Shuttle
repository. Install the dependencies once in each OLMT Python environment:

```bash
python -m pip install numpy pandas netCDF4 matplotlib requests aiohttp aiofiles 'pydantic>=2' PyYAML
cd /path/to/elm-olmt
python tools/fluxnet_shuttle_to_olmt.py US-MMS \
  --output-root ../inputdata/atm/datm7/CLM1PT_data/fluxnet_shttle
```

The output is:

```text
../inputdata/atm/datm7/CLM1PT_data/fluxnet_shttle/
  current_US-MMS.txt
  1x1pt_US-MMS_YYYYMMDD/
    all_hourly.nc
    observations.csv
    provenance.json
    shuttle_snapshot.csv
    plots/TBOT.png (and one PNG for each other forcing variable)
    raw/AMF_US-MMS_FLUXNET_*.zip
```

The converter accepts `FLUXMET_HH`/`FLUXMET_HR` and
`FULLSET_HH`/`FULLSET_HR` products. For `HH`, it averages each pair of
half-hourly meteorology values to one hourly value and sums the two
precipitation amounts before converting to a rate. It prefers the consolidated `*_F`
meteorology fields, then uses a physically valid MDS or ERA alternative for
individual bad or missing records. It removes February 29 for ELM's no-leap calendar, converts
the source units, derives specific humidity from temperature, vapor pressure
deficit, and pressure, and packs the seven required meteorology fields as
`int16` with `scale_factor` and `add_offset`. It reads the measurement height
from the archive's BIF metadata; `--height` overrides that value. Remaining
short gaps are filled by time interpolation (nearest value at a record edge).
The default maximum consecutive gap is 24 hours; longer gaps stop conversion
with the affected variable, length, and time. Set `--max-gap-hours N` on the
converter command or `max_gap_hours = N` in the config's `[fluxnet_shuttle]`
section to change this limit. The number of filled hourly values for each
variable, selected source counts, and gap limit are recorded in `provenance.json`.
FLUXNET hourly timestamps are local standard time without daylight saving
time. The converter reads `UTC_OFFSET` from the product's BIF table and shifts
all meteorology to the UTC clock used by ELM's CPL_BYPASS solar geometry before
removing February 29. It requires a whole-hour offset; a missing or fractional
offset stops conversion rather than silently misaligning radiation. The few
UTC hours outside the product's first or last local calendar year are filled
from the nearest available hour, and their count is recorded in provenance.
An unchanged ZIP is reconverted into a new version when an older saved version
lacks this UTC alignment; the old version remains intact.
Cases with an explicit `metdir` pointing to an older version must be updated.
Their existing calibration results used misaligned shortwave and should be
rerun before interpreting fitted photosynthesis parameters.
Each new version includes a PNG for TBOT, QBOT, WIND, PSRF, FSDS, FLDS,
PRECTmms, and ZBOT. Each plot shows monthly hourly means and the mean
seasonal cycle. The blue band is the hourly mean ±1 standard deviation
(bounded by observed minima and maxima); the orange band spans the hourly
minimum to maximum for each month. Seasonal bands pool the same calendar
month across years. Precipitation is plotted in mm per hour on a symmetric
log scale so its mean and extremes remain visible together. To update plots
from saved NetCDF without downloading again, use `--replot` with the site and
output root shown above.

`observations.csv` contains monthly GPP, NEE, ecosystem respiration, latent
heat, and sensible heat where available. Carbon values are in
`g C m-2 d-1`; heat values are in `W m-2`. When an SP run requests `FPSN`,
the table loader matches it to `GPP_NT_CUT_REF` and converts the GPP value
and uncertainty to `umol CO2 m-2 s-1`, the units of ELM's `FPSN` history
field. The saved table retains its original GPP label and values. Missing
uncertainties use OLMT's established error floor and fraction. With
`sitegroup = fluxnet_shuttle`, OLMT refreshes the selected site's inputs when
creating a case. Select matching observations with:

```ini
[observations]
location = shuttle
format = table
variables = FPSN, EFLX_LH_TOT
startyear = 1999
endyear = 2023
```

For a nonensemble run, also include `[postprocessing]` with a matching
frequency and year range. After the model run finishes, OLMT saves plots in
the case's `diagnostics/` directory. Variables listed in `[observations]`
appear over the model line, with a shaded uncertainty
range where one is available. Missing observations are omitted. This is a
plot comparison; it does not calculate calibration scores.

### Methane observations

The Shuttle AmeriFlux `FLUXNET/FULLSET` ZIP does not provide methane flux.
AmeriFlux calls measured methane flux `FCH4` in its separate BASE product,
in `nmol CH4 m-2 s-1`. Download the US-MBP BASE ZIP from AmeriFlux using your
AmeriFlux account and put it under the inputdata directory. Then add its path
to a single-site OLMT config:

```ini
[fluxnet_shuttle]
# Replace this example name with the downloaded BASE ZIP filename.
ch4_base_file = /inputdata/atm/datm7/CLM1PT_data/fluxnet_shttle/AMF_US-MBP_BASE-BADM.zip

[observations]
location = shuttle
format = table
variables = FCH4
```

The path may also point to the extracted `AMF_US-MBP_BASE_HH_*.csv` or
`AMF_US-MBP_BASE_HR_*.csv`. On Docker, put the file under the host inputdata
directory; the wrapper translates `/inputdata/...` to the matching host path.
Enable ELM methane output with `use_lch4 = .true.` in `[case_options]`.
The converter selects measured `FCH4`, skips missing values, and writes a
monthly mean only when at least 80% of that month's half-hourly or hourly
readings are valid. It converts to `kg C m-2 s-1`, matching ELM's `FCH4`
history field, and estimates uncertainty as the larger of 15% of the monthly
mean's magnitude or 1 nmol CH4 m-2 s-1. These BASE methane values are **not
gap-filled**. The BASE file is copied into the saved site's `raw/` directory;
its SHA-256, filename, and number of usable months are recorded in
`provenance.json`. A changed BASE file creates a new saved site version even
if the Shuttle ZIP is unchanged. For a data-only conversion outside OLMT, use
`--ch4-base-file /path/to/AMF_US-MBP_BASE-BADM.zip`.
The observed `FCH4` is turbulent flux without a storage correction, so
compare it with modeled total methane emission with that limitation in mind.
The uncertainty estimate is a calibration weight, not a reported tower
uncertainty. Cite the AmeriFlux BASE product separately from the Shuttle
FLUXNET product.

FLUXNET-CH4 also defines a separate gap-filled methane variable,
`FCH4_ANNOPTLM`; this BASE importer does not use that product. See the
[FLUXNET-CH4 variable definitions](https://fluxnet.org/data/fluxnet-ch4-community-product/data-variables/)
and [AmeriFlux BASE product](https://ameriflux.lbl.gov/data/flux-data-products/base-publish/).

`[fluxnet_shuttle] enabled = true` also enables Shuttle for another sitegroup.
Set `enabled = false` explicitly to disable it when using the
`fluxnet_shuttle` sitegroup. The `output_root` and `height` options remain
available in this section.

The output root defaults to the path shown above under the configured
`inputdata` directory. `config_files/US-MMS_SP_shuttle_flnr_mbbopt_30.cfg`
sets up a 50-year SP run starting in 1974, one 25-year forcing cycle before
the 1999–2023 observation period. It samples `flnr` and `mbbopt` in a
32-member ensemble and compares monthly FPSN with AmeriFlux GPP, plus latent
heat. Shuttle mode requires `runtype = site`, `mettype = site`, and
`use_cpl_bypass = True`.

For Docker, build the Shuttle dependency layer once. The wrapper selects it
automatically when the sitegroup enables Shuttle. It refreshes the site on the
host before launching Docker, then uses that checked version inside the
container. Set `OLMT_SHUTTLE_PYTHON` to a host Python with the dependencies
above if the default `../.venv-fluxnet-shuttle/bin/python` is unavailable:

```bash
docker build -f docker/Dockerfile.shuttle -t elmv3-shuttle:latest .
./docker/run_olmt.sh config_files/US-MMS_SP_shuttle_flnr_mbbopt_30.cfg
```

The ordinary `./docker/run_olmt.sh --shell` opens the base `elmv3` image.
For an interactive shell with Shuttle available, run
`OLMT_DOCKER_IMAGE=elmv3-shuttle:latest ./docker/run_olmt.sh --shell` on the
host. Shuttle is already present in that image; installing it from GitHub
inside the container is unnecessary.
If `elm_olmt.py` is invoked directly inside Docker, a TLS failure can make
Shuttle's live catalogue empty. OLMT then uses a complete cached site version
and warns that it could not check for updates. The warning prints a command
to refresh only the Shuttle data from the host, without starting OLMT. For
US-MMS in the default layout, exit Docker and run this from `elm-olmt`:

```bash
../.venv-fluxnet-shuttle/bin/python tools/fluxnet_shuttle_to_olmt.py US-MMS \
  --output-root ../inputdata/atm/datm7/CLM1PT_data/fluxnet_shttle
```

The Docker layer uses the official Shuttle source at commit
`028818791fef116db03e97f3f6b0aebdf1a89e90`, copied into
`vendor/fluxnet_shuttle` under its BSD 3-Clause license.

For a Docker forcing smoke run, use the included
`tests/config_files/US-MMS_shuttle_docker_smoke.cfg`:

```bash
./docker/run_olmt.sh tests/config_files/US-MMS_shuttle_docker_smoke.cfg
```

OLMT generates the site domain and surface data during case setup. The smoke
config uses the existing `Fluxnet2015` site metadata table because it includes
US-MMS; the forcing coordinates come from the Shuttle snapshot. The smoke run
simulates one accelerated spinup year and does not compare observations with a
calendar-year simulation. The wrapper prepares the Shuttle forcing and selects
the `elmv3-shuttle:latest` image for this config.

To repeat conversion without another download, pass both `--snapshot-file`
and `--archive` with the saved files. The generated product is licensed CC BY
4.0; cite the exact product shown in `provenance.json` and follow the archive's
`DATA_POLICY_LICENSE_AND_INSTRUCTIONS.txt`.
