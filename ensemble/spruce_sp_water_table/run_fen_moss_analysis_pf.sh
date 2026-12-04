#!/bin/bash
#SBATCH --job-name=SPWTfenmoss
#SBATCH --account=hpcl-cli185
#SBATCH --partition=parallel
#SBATCH --qos=normal
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=8
#SBATCH --mem=32G
#SBATCH --time=02:00:00
#SBATCH --output=/scratch/hpcl-cli185/zdr/e3sm_run/UQ/analysis/SPRSPWT512_FENMOSS100_20261028/score_%j.log

set -euo pipefail

olmt_root=/projects/hpcl-cli185/proj-shared/zdr/elm-olmt
analysis_root=/scratch/hpcl-cli185/zdr/e3sm_run/UQ/analysis/SPRSPWT512_FENMOSS100_20261028
run_root=/scratch/hpcl-cli185/zdr/e3sm_run/UQ/ensembles
base_case=SPRSPWT512_FENMOSS100_20261028_US-SPR_ICBELMBC
python=/projects/hpcl-cli185/proj-shared/zdr/conda/envs/OLMT_pf/bin/python
observations=data/spruce/spruce079/spruce_daily_water_table_processed_20250408.nc
parm_list=ensemble/spruce_sp_water_table/parm_list_SPRUCE_SP_ambient_WT_20261028.txt
samples=ensemble/spruce_sp_water_table/samples_SPRUCE_SP_ambient_WT_sobol512_20261028.txt

mkdir -p "$analysis_root" "$analysis_root/matplotlib"
export MPLCONFIGDIR="$analysis_root/matplotlib"
export OPENBLAS_NUM_THREADS=1
export OMP_NUM_THREADS=1
cd "$olmt_root"

"$python" -m ensemble.spruce_sp_water_table.score_monthly_wt \
  --run-root "$run_root" \
  --base-case "$base_case" \
  --observations "$observations" \
  --parm-list "$parm_list" \
  --samples "$samples" \
  --output-dir "$analysis_root/monthly" \
  --workers 8

"$python" -m ensemble.spruce_sp_water_table.score_ambient_wt \
  --run-root "$run_root" \
  --base-case "$base_case" \
  --observations "$observations" \
  --parm-list "$parm_list" \
  --samples "$samples" \
  --output "$analysis_root/iceaware_scores.csv"
