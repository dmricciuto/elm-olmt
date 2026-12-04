#!/usr/bin/env bash
set -euo pipefail
for member in 00001 00002 00003 00004 00005; do
  python elm_olmt.py \
    --config "tests/experiments/SPRMOSS_PHYS5_LOWMOSS_TREAT_DIAG_DOCKER_20261123/configs/launch_g${member}.cfg" \
    > "/code/elm-olmt/tests/experiments/SPRMOSS_PHYS5_LOWMOSS_TREAT_DIAG_DOCKER_20261123/production_g${member}.log" 2>&1
done
