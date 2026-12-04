#!/bin/bash -l
#SBATCH --account=hpcl-cli185
#SBATCH --partition=parallel
#SBATCH --qos=normal
#SBATCH --constraint=PF
#SBATCH --nodes=1
#SBATCH --ntasks=3
#SBATCH --cpus-per-task=1
#SBATCH --mem-per-cpu=4g
#SBATCH --time=02:00:00
#SBATCH --job-name=run.multicanopy_pairfix3
#SBATCH --output=/scratch/hpcl-cli185/zdr/e3sm_run/UQ/ensembles/SPRMULTICANOPY_PAIRFIX3_20261124.restart.%j.log

set -euo pipefail

executable=/scratch/hpcl-cli185/zdr/e3sm_run/SPRMULTICANOPY_PAIRFIX3_20261124_US-SPR_ICB1850CNRDCTCBC_ad_spinup/bld/e3sm.exe
run_root=${RUN_ROOT:-/scratch/hpcl-cli185/zdr/e3sm_run/UQ/ensembles/SPRMULTICANOPY_PAIRFIX3_20261124_US-SPR_ICB1850CNRDCTCBC_ad_spinup_restart}
case_root=/scratch/hpcl-cli185/zdr/e3sm_cases/SPRMULTICANOPY_PAIRFIX3_20261124_US-SPR_ICB1850CNRDCTCBC_ad_spinup

export OMP_NUM_THREADS=1
source "$case_root/.env_mach_specific.sh"

pids=()
for member in g00001 g00002 g00003; do
  (
    cd "$run_root/$member"
    srun --exclusive --nodes=1 --ntasks=1 --cpus-per-task=1 \
      "$executable" > e3sm_log.txt 2>&1
    echo "$member completed"
  ) &
  pids+=("$!")
done

status=0
for pid in "${pids[@]}"; do
  wait "$pid" || status=1
done
exit "$status"
