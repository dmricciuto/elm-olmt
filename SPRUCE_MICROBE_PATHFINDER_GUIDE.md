# Running SPRUCE with ELM-Peatlands-Microbe on Pathfinder or Docker

## Purpose

This guide describes how to run the SPRUCE site experiment using the `ELM-Peatlands-Microbe` branch of E3SM and the reference configuration supplied with OLMT. It covers both Pathfinder and a portable local Docker workflow.

The reference experiment uses:

- Three SPRUCE topounits
- Carbon, nitrogen, and phosphorus biogeochemistry
- The microbial decomposition model
- The revised microbial methane model
- Aqueous DOM transport and saturated-zone macrodispersion
- Peatland hydrology and peat compaction
- Ambient and non-elevated-CO2 SPRUCE warming treatments
- Daily diagnostic output for hydrology, vegetation, DOM, acetate, methane, and nutrients

The current parameter choices are working calibration values. They remain under scientific evaluation and should not yet be treated as final validated parameters.

## Reference versions

The tested reference versions as of September 24, 2026 are:

| Repository | Branch | Reference commit |
|---|---|---|
| E3SM | `ELM-Peatlands-Microbe` | `d57e9490e7` |
| OLMT | `main` | `d6d13b4` |

The shared Pathfinder E3SM checkout is located at:

```text
/projects/hpcl-cli185/proj-shared/zdr/E3SM-Peatlands-Microbe
```

It contains the current source code and Pathfinder machine configuration changes.

## 1. Obtain OLMT

Each user should normally have a personal OLMT checkout so that configuration changes and analysis files do not interfere with other users.

```bash
cd /projects/hpcl-cli185/proj-shared/$USER
git clone https://github.com/dmricciuto/elm-olmt.git
cd elm-olmt
```

If OLMT has already been cloned, update it before starting:

```bash
cd /projects/hpcl-cli185/proj-shared/$USER/elm-olmt
git pull origin main
```

The reference SPRUCE configuration is:

```text
config_files/SPRUCE_microbe_20260924.cfg
```

Make a personal copy rather than editing the reference file:

```bash
cp config_files/SPRUCE_microbe_20260924.cfg \
   config_files/SPRUCE_microbe_${USER}.cfg
```

## 2. Choose an E3SM checkout

There are two supported approaches.

### Option A: Use the shared E3SM checkout

This is the fastest way to begin and avoids maintaining another large E3SM checkout. In the copied OLMT configuration, replace the `[machine]` section with:

```ini
[machine]
machine_name = pathfinder
modelroot = /projects/hpcl-cli185/proj-shared/zdr/E3SM-Peatlands-Microbe
```

The shared source tree should be treated as read-only. Personal cases, run directories, and generated inputs will still be created under the individual user's Pathfinder scratch space.

### Option B: Clone the branch

Use this option when modifying ELM source code or when an independent, fixed checkout is needed.

```bash
cd /projects/hpcl-cli185/proj-shared/$USER

git clone --branch ELM-Peatlands-Microbe --single-branch \
  git@github.com:ORNL-Ecosystem-Projects/E3SM.git \
  E3SM-Peatlands-Microbe

cd E3SM-Peatlands-Microbe
git submodule update --init --recursive --depth 1
```

If the checkout is placed at the path above, use this `[machine]` section:

```ini
[machine]
machine_name = auto
modelroot_name = E3SM-Peatlands-Microbe
```

On Pathfinder, OLMT will resolve that name to:

```text
/projects/hpcl-cli185/proj-shared/$USER/E3SM-Peatlands-Microbe
```

## 3. Give the experiment a unique name

Set a descriptive `case_prefix` in the `[simulation]` section of the copied configuration. This prevents different experiments from being confused and makes their case and run directories easier to identify.

```ini
[simulation]
case_prefix = initials_experiment_name
runtype = site
sites = US-SPR
sitegroup = AmeriFlux
```

The default Pathfinder locations are:

```text
/scratch/hpcl-cli185/$USER/e3sm_cases
/scratch/hpcl-cli185/$USER/e3sm_run
```

## 4. Run the workflow

From the OLMT directory, run:

```bash
python3 ./elm_olmt.py \
  --config config_files/SPRUCE_microbe_${USER}.cfg
```

OLMT will create the required ad-spinup, final-spinup, transient, and treatment cases. It builds the first compatible case and shares that executable with the dependent cases. The jobs are then submitted with scheduler dependencies so that each stage begins after its required predecessor completes successfully.

OLMT uses the MCT driver by default on Pathfinder. The reference configuration also sets `disable_git = True`, so CIME source-state checking is disabled during case setup.

## 5. What the reference configuration runs

The full reference experiment requests:

| Stage | Duration |
|---|---:|
| Accelerated decomposition spinup | 200 years |
| Final spinup | 400 years |
| Transient simulation | 165 years, beginning in 1850 |
| SPRUCE treatments | 9 years |

`force_full_spinup_cycles = True` ensures that OLMT runs the complete requested spinup durations rather than shortening them to align forcing cycles.

The treatment simulations include:

- Ambient enclosure forcing (`TAMB`)
- `+0.00 degrees C`
- `+2.25 degrees C`
- `+4.50 degrees C`
- `+6.75 degrees C`
- `+9.00 degrees C`

The elevated-CO2 treatments are retained in the input-data collection for future use but are not enabled in this configuration.

## 6. Useful options

### Create cases without building or submitting

To inspect generated case settings and namelists before committing resources, add this to `[simulation]`:

```ini
setup_only = True
```

Remove the option or set it to `False` for a real run.

### Run a short smoke test

For an initial workflow test, reduce the run lengths in a separate copy of the configuration:

```ini
[run_lengths]
nyears_ad = 1
nyears_final = 1
nyears_trans = 1
trans_startyear = 1850
force_full_spinup_cycles = False
rest_option = nyears
rest_n = 1
```

The treatment duration and postprocessing year range should also be shortened or disabled for a smoke test. Do not use the resulting one-year states for scientific analysis.

### Select treatments

The numbered `[treatment1]`, `[treatment2]`, and subsequent sections define the SPRUCE treatment cases. Unneeded treatment sections can be removed from a copied configuration. Each treatment supplies a name, a forcing directory, and any forcing modification such as added CO2.

### Reuse an executable

OLMT normally builds the first case and reuses its executable for the remaining compatible cases in the workflow. An existing executable can also be selected with `exeroot`, but it should only be reused when the E3SM source revision and all build-time options are compatible with the new experiment.

### Change diagnostic output

The `[postprocessing]` section controls the variables, frequency, years, topounit columns, and PFTs extracted after a run. For example:

- A variable ending in `_col` is extracted for the column indices listed under `cols`.
- A variable ending in `_pft` is extracted for the PFT indices listed under `pfts`.
- `frequency = daily` requests daily processed output.

Reducing the variable list or requested years can substantially reduce postprocessing time and storage for exploratory runs.

### Change parameters

The base parameter file is:

```text
parameter_files/clm_params_Peatlands_Microbe_20260924.nc
```

The `[parameters]` section applies experiment-specific overrides without modifying the source parameter file. The reference configuration currently overrides:

- Microbial-methane denitrification rate multiplier
- Saturated-zone DOM macrodispersion
- Moss fine-root-to-leaf allocation ratio

Parameter changes should be recorded in the configuration used for the run. The methane, DOM transport, nutrient, and peat accumulation parameters are still being evaluated.

## 7. Important model switches

The reference configuration includes the following major switches:

| Setting | Purpose |
|---|---|
| `use_cpl_bypass = True` | Runs ELM with site meteorological forcing through the coupler-bypass workflow. |
| `nutrients = CNP` | Enables carbon, nitrogen, and phosphorus biogeochemistry. |
| `use_humhol = .true.` | Enables the runtime peatland/topounit configuration and its peatland defaults. |
| `use_microbe_methane = .true.` | Enables microbial decomposition and the revised methane pathway. |
| `use_lch4 = .true.` | Enables the land methane infrastructure required by this experiment. |
| `use_fen_bog_drainage = .true.` | Includes the nominal SPRUCE fen in the shared bog/lagg drainage treatment; OLMT sets the outlet 0.40 m below the hollow surface. |
| `use_moss_understory = .true.` | Solves moss beneath vascular patches; CN also tracks its separate biological state. |
| `use_surface_structure_shading = .false.` | Leaves fen boardwalk shading off; snow retention is configured separately. |
| `do_budgets = .false.` | Disables the expensive strict budget checks for this production configuration. |

Several lower-level peatland and microbial options now default appropriately when `use_humhol = .true.`. They do not need to be repeated in the OLMT configuration unless a sensitivity experiment is deliberately overriding a default.

## 8. Input data

Pathfinder uses the shared E3SM input-data archive:

```text
/projects/hpcl-cli185/world-shared/e3sm/inputdata
```

The SPRUCE configuration uses plot-specific forcing under:

```text
SPRUCE_data/2024_version
```

It also uses constant observed nitrogen deposition of `0.54 g N m-2 yr-1` from:

```text
lnd/clm2/ndepdata/ndep_constant_0p54_gNm2yr.nc
```

These inputs are already installed in the shared Pathfinder input-data tree.

## 9. Local Docker workflow

The Docker workflow provides a portable way to build and run the same ELM branch on a Linux, macOS, or Windows workstation. Docker Desktop or an equivalent Docker installation is required.

### Clone the model, OLMT, and portable input data

Create an empty working directory and clone all three repositories as siblings:

```bash
mkdir ELM-Peatlands-work
cd ELM-Peatlands-work

git clone --branch ELM-Peatlands-Microbe --single-branch \
  https://github.com/ORNL-Ecosystem-Projects/E3SM.git \
  E3SM-Peatlands-Microbe

git -C E3SM-Peatlands-Microbe \
  submodule update --init --recursive --depth 1

git clone https://github.com/dmricciuto/elm-olmt.git

git clone https://github.com/dmricciuto/TES_SFA_ELMdata.git \
  inputdata
```

The resulting layout must be:

```text
ELM-Peatlands-work/
├── E3SM-Peatlands-Microbe/
├── elm-olmt/
└── inputdata/
```

The `TES_SFA_ELMdata` repository is a reduced E3SM input-data tree for the US-SPR and US-MOz site simulations. It includes:

- Site domain, surface, and land-use files
- US-MOz coupler-bypass meteorology
- All ambient and elevated-CO2 SPRUCE enclosure forcing files
- Site subsets of aerosol, nitrogen and phosphorus deposition, lightning, and population-density data
- CO2, SNICAR, CNP, and runoff-mapping inputs needed during setup and execution
- A two-site `TES_SFA` PTCLM site group

The tracked payload is approximately 53 MiB, and no individual input file approaches the 50 MiB target. It replaces the much larger global E3SM input-data archive for these two site simulations.

### Validate the input-data checkout

Run the bundled checksum and NetCDF validation before the first simulation:

```bash
cd inputdata
python3 scripts/validate_bundle.py
cd ..
```

The validator checks the distributed SHA-256 manifest, opens the essential NetCDF files, verifies that the spatial forcing files are site subsets, and checks the bundle size limits.

### Obtain the `elmv3` Docker image

There are two ways to obtain the build environment.

#### Option A: Build the image locally

This option works immediately and builds an image for the host computer's native architecture:

```bash
docker build -t elmv3:latest ./elm-olmt/docker
```

The build compiles OpenMPI, HDF5, NetCDF-C, NetCDF-Fortran, PnetCDF, and the Python packages required by OLMT, so the first build can take a while.

Architecture matters:

- On an Apple Silicon Mac, `elmv3:latest` is an ARM64 image.
- On a typical Intel or AMD Linux workstation, it is an AMD64 image.
- Do not export the ARM64 `elmv3:latest` image and give it to an AMD64 user as though it were native.

Confirm the architecture with:

```bash
docker image inspect elmv3:latest \
  --format '{{.Os}}/{{.Architecture}}'
```

#### Option B: Pull a published image

A prebuilt image should be published through a container registry rather than committed as a tar file to either Git repository. The recommended destination is GitHub Container Registry, using a versioned, multi-platform image such as:

```text
ghcr.io/dmricciuto/elmv3:20260924
```

Once that package has been published and made public, users will be able to run:

```bash
docker pull ghcr.io/dmricciuto/elmv3:20260924

export OLMT_DOCKER_IMAGE=ghcr.io/dmricciuto/elmv3:20260924
```

The registry image has not yet been published; until it is available, build `elmv3:latest` locally or download the appropriate architecture-specific archive:

| Host architecture | Image archive | Approximate size |
|---|---|---:|
| Apple Silicon/ARM64 | [Download `elmv3_arm64.tar` from Google Drive](https://drive.google.com/file/d/1NOchUsmqsaDfDIctBGBbYq2k8XgQvB4Y/view?usp=share_link) | 593 MiB |
| Intel or AMD/AMD64 | [Download `elmv3_amd64.tar` from Google Drive](https://drive.google.com/file/d/1u9z5LnRZpLcxT7GLZf1mtWHXaN819kbm/view?usp=share_link) | 609 MiB |

These tar archives are external distribution artifacts and should not be added to either Git repository.

For reference, the local archives and SHA-256 checksums are:

```text
elmv3_amd64.tar  6b30ebbb58bdbded799d6e5a844703e8d7d2b3f13485dc4155b84434dea43775
elmv3_arm64.tar  277bf5b95012c413ab0a2c9758910b5844cd678cd63fabd28d732cd048d67e76
```

Load the archive matching the host architecture with one of these commands:

```bash
docker load --input elmv3_amd64.tar
# or
docker load --input elmv3_arm64.tar
```

The archives load as `elmv3:amd64` and `elmv3:latest`, respectively. Select the AMD64 archive when using the OLMT wrapper with:

```bash
export OLMT_DOCKER_IMAGE=elmv3:amd64
```

### Create the output volume

Create a persistent Docker volume for cases, builds, model output, and processed results. The second command gives the container's non-root user permission to write to it:

```bash
docker volume create elmoutput

docker run --rm \
  -v elmoutput:/output \
  alpine:latest chown -R 1000:1000 /output
```

The volume persists after an individual container exits. Inspect it with `docker volume inspect elmoutput` or replace it with a host directory by setting `OLMT_OUTPUT`.

### Run the portable SPRUCE smoke test

From the top-level `ELM-Peatlands-work` directory:

```bash
cd elm-olmt

./docker/run_olmt.sh \
  tests/config_files/SPRUCE_microbe_portable_smoke.cfg
```

The wrapper mounts:

| Host resource | Container location |
|---|---|
| The common working directory | `/code` |
| The portable input-data repository | `/inputdata` |
| The `elmoutput` volume | `/output` |

The smoke configuration runs one year of accelerated spinup with the microbial decomposition and revised methane model. It uses explicit site-input paths and therefore does not require any global surface or forcing datasets.

To open an interactive shell with the same mounts:

```bash
./docker/run_olmt.sh --shell
```

### Run the full SPRUCE experiment in Docker

Make a Docker-specific copy of the full configuration:

```bash
cp config_files/SPRUCE_microbe_20260924.cfg \
   config_files/SPRUCE_microbe_docker.cfg
```

Keep this machine section:

```ini
[machine]
machine_name = auto
modelroot_name = E3SM-Peatlands-Microbe
```

Change the site group in `[simulation]` to the group supplied by the portable data repository:

```ini
sitegroup = TES_SFA
```

Add the following explicit paths to `[case_options]`:

```ini
domainfile = %(inputdata)s/sites/US-SPR/domain.nc
surffile = %(inputdata)s/sites/US-SPR/surfdata.nc
pftdynfile = %(inputdata)s/sites/US-SPR/surfdata.pftdyn.nc
aero_file = %(inputdata)s/sites/US-SPR/aerosol.nc
stream_fldfilename_ndep = %(inputdata)s/sites/US-SPR/ndep.nc
stream_fldfilename_pdep = %(inputdata)s/sites/US-SPR/pdep.nc
stream_fldfilename_popdens = %(inputdata)s/sites/US-SPR/popdens.nc
stream_fldfilename_lightng = %(inputdata)s/sites/US-SPR/lightning.nc
```

The treatment forcing paths in the reference configuration already resolve beneath `/inputdata/SPRUCE_data/2024_version`, and both ambient and elevated-CO2 enclosure files are included in `TES_SFA_ELMdata`.

Give the Docker experiment a unique prefix in `[simulation]`, then launch it with:

```bash
./docker/run_olmt.sh \
  config_files/SPRUCE_microbe_docker.cfg
```

The full 200-year ad-spinup, 400-year final-spinup, transient, and treatment workflow is computationally substantial. Run the portable one-year smoke test first.

### Override Docker paths or image selection

The wrapper accepts the following environment variables:

| Variable | Purpose |
|---|---|
| `OLMT_DOCKER_IMAGE` | Docker image tag to run |
| `OLMT_MODELS_DIR` | Host directory mounted at `/code` |
| `OLMT_INPUTDATA` | Host input-data directory mounted at `/inputdata` |
| `OLMT_OUTPUT` | Host directory or Docker volume mounted at `/output` |
| `OLMT_DOCKER_PLATFORM` | Optional requested platform, such as `linux/amd64` |

For example, to keep output in a host directory instead of a Docker volume:

```bash
mkdir -p "$PWD/local_output"

OLMT_OUTPUT="$PWD/local_output" \
./docker/run_olmt.sh \
  tests/config_files/SPRUCE_microbe_portable_smoke.cfg
```

Using a native image is preferred. `OLMT_DOCKER_PLATFORM=linux/amd64` can request AMD64 emulation on an ARM host, but model builds and simulations will generally be slower.

## 10. Recommended image publication workflow

For team distribution, publish `elmv3` as a public, versioned image in GitHub Container Registry rather than uploading the 609 MiB tar archive to Git. The target should support both `linux/amd64` and `linux/arm64`, allowing the same pull command on Linux workstations and Apple Silicon Macs.

Recommended tags are:

```text
ghcr.io/dmricciuto/elmv3:20260924
ghcr.io/dmricciuto/elmv3:latest
```

The versioned tag should be used in reproducible experiment instructions. `latest` can follow the newest tested image.

Because the Dockerfile compiles several large libraries, cross-building both architectures through emulation may be slow. Prefer native AMD64 and ARM64 builders or an automated multi-platform registry build. After publication, record the immutable registry digest in this document alongside the source commits.

## 11. Before using results scientifically

Before interpreting a new experiment, confirm that:

1. The run used the intended E3SM and OLMT revisions.
2. The copied configuration was saved with the results.
3. The expected three topounits and PFT fractions were generated.
4. The requested microbial decomposition, methane, and aqueous-transport switches appear in `user_nl_elm` or the generated namelist.
5. Spinup stages completed successfully and the transient used the intended final-spinup restart.
6. Vegetation productivity, peat carbon, water table, DOM, acetate, and methane profiles are physically reasonable before treatment responses are analyzed.

Please report setup, build, dependency-submission, or missing-input-data problems along with the exact OLMT configuration, E3SM commit, case name, and relevant case log.
