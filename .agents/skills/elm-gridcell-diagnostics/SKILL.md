---
name: elm-gridcell-diagnostics
description: Plot and compare named single-gridcell ELM outputs and observations, including PFT, topounit, water table, peat, DOM, nutrient, C14, and methane diagnostics.
---

# Single-gridcell diagnostics

Read model inputs, run outputs, and observations without changing them. Verify each case's effective namelist, parameter file, executable, restart, and completion before comparison. Find a field by name and dimensions rather than assuming a history tape. Inspect calendar, timestamps, averaging interval, units, fill values, active flags, and subgrid weights.

Distinguish patch values, topounit values, and gridcell means. For a SPRUCE bog mean, use hummock and hollow area weights renormalized to those two units and exclude the fen. Apply physical PFT area weights once for vascular contributions. When a biological moss overlay is active, use its biological activity and weight for carbon/nutrient outputs, while physical `TLAI` and energy fluxes retain their physical-area meanings. Verify topounit labels from surface metadata; never infer them solely from array position.

Convert rates with actual interval lengths and model calendar. Label CH4, CO2, and C mass distinctly. Compare observed and model water tables on matched dates and use the same ice mask for each case. For soil carbon restart profiles, check whether a variable is concentration (`gC m-3`) or layer stock (`gC m-2`); integrate concentration by layer thickness. Convert accelerated pools before comparing with normal spinup. For porewater profiles, confirm depth reference and porewater-versus-bulk units.

Save a readable PNG or PDF plus an inspectable numerical table or JSON summary. State run paths, weights, masks, formulas, and missing variables. Separate measured results from scientific interpretation and flag a failed or partial run prominently.
