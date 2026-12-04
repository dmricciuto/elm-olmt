---
name: olmt-ensemble-analysis
description: Audit, rank, and calibrate an OLMT ensemble, including sample-to-member mapping, observational targets, surrogates, and MCMC when requested.
---

# OLMT ensemble analysis

Use for broad member ranking, surrogate fitting, or MCMC, even with a small member count. Start with the exact ensemble root, sample file, model revision, phases and treatments, observation sources, target variables, period, and objective. Do not invent a calibration objective. Keep simulation inputs read-only and write analysis artifacts in a named output directory.

Inventory every expected member and phase. Confirm terminal model dates, logs, restart and history files, and postprocessing status. Verify sample-row to member indexing against each staged parameter file; do not infer zero- or one-based indexing from filenames. Record transforms, bounds, units, PFT indices, and fixed settings. Check that members share the intended executable, forcing, surface data, calendar, restart chain, and effective namelist.

Align observations and model timestamps, including leap-day handling and ice masks. Check units and dimensions before scoring. For SPRUCE bog means renormalize hummock and hollow weights and exclude the fen unless the objective specifies otherwise. Save one row per expected member with parameters, completeness, metrics, and exclusion reason. Plot leading members and ensemble spread against observations, including seasons and topounits that an aggregate score can hide.

For a surrogate, document training split, input transforms, held-out accuracy, parameter bounds, and predictions checked against actual members. Run MCMC only when requested; record prior, likelihood, error assumptions, seeds, convergence, and posterior predictive checks. A surrogate optimum is not a verified ELM result until directly simulated. Return a reproducible manifest, metrics table, figures, and limitations from missing members, incomplete spinup, surrogate error, and observation coverage.
