---
name: olmt-config
description: Create or revise an elm-olmt configuration or ensemble samples file from a known case, validating site, machine, forcing, spinup, history, and parameter settings without launching a run.
---

# OLMT configuration

Use a known working config as the template. Resolve scientific choices from the user's request and existing case evidence; do not silently choose a new parameterization. Inspect the config parser and generated case behavior when an option's meaning is uncertain. Keep test configs under `tests/` when they are not production defaults.

Record the intended model root, machine/container, inputdata root, run and case roots, site/topounits, parameter and surface files, forcing, run phases, restarts, and output history variables. Verify the effective `ATM_NCPL`, `LND_NCPL`, `ELM_BLDNML_OPTS`, namelist, and history tape settings. For new SPRUCE tests use an hourly model step (`tstep = 1`) unless instructed otherwise. Do not put redundant `stop_n` or `rest_n` into default configs; the restart needed by the next phase must exist at the phase boundary.

For a sample file, verify delimiter, header, parameter names, transforms, units, bounds, and row-to-member indexing against the active OLMT reader. Distinguish ensemble members, MPI ranks, CPUs, and nodes. Do not claim a config is validated by running `elm_olmt.py`: that command may create cases or submit jobs. Use focused non-submitting checks and inspect the diff.

On Pathfinder use a login shell and verify the configured account and actual paths. For Docker site cases, ensure the machine/CIME path provides `-DCPL_BYPASS` to driver and ELM. Older ELM tags may require the explicit legacy compatibility settings; use them only after checking that checkout's supported namelist variables and CPP flags.

Return the config and sample paths, effective settings checked, tests run, and any unresolved path or science assumptions. Launch and postprocessing are separate user-authorized actions.
