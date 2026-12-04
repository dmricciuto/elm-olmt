---
name: elm-code-trace
description: Trace a bounded ELM parameter, namelist option, state variable, or process through a specified E3SM checkout and active OLMT case without changing code.
---

# ELM code trace

Confirm the exact E3SM checkout and commit supplied for the case before searching. If the OLMT case points to a different model root, report that discrepancy. Use `rg` for definitions and calls, then read the smallest relevant code around them. Trace input to active runtime path and, when relevant, flux or state to history and restart output. Check CPP, compset, namelist, PFT and topounit conditions, and units. An identifier match alone is not evidence the code executes in the named case; inspect its generated namelist when available.

Keep the code and run read-only. Return an absolute-path, line-numbered call or data-flow map with active branch conditions, source of values, units, and any unresolved step. Scientific choices and code changes belong to the main task, not this trace.
