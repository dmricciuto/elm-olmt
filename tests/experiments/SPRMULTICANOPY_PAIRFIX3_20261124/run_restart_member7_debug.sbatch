#!/bin/bash -l
#SBATCH --account=hpcl-cli185
#SBATCH --partition=parallel
#SBATCH --qos=normal
#SBATCH --constraint=PF
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=1
#SBATCH --mem-per-cpu=4g
#SBATCH --time=00:20:00
#SBATCH --job-name=debug.multicanopy_m7
#SBATCH --output=/scratch/hpcl-cli185/zdr/e3sm_run/UQ/ensembles/SPRMULTICANOPY_PAIRFIX3_20261124.member7.%j.log

set -euo pipefail

executable=/scratch/hpcl-cli185/zdr/e3sm_run/SPRMULTICANOPY_PAIRFIX3_20261124_US-SPR_ICB1850CNRDCTCBC_ad_spinup/bld/e3sm.exe
run_dir=/scratch/hpcl-cli185/zdr/e3sm_run/UQ/ensembles/SPRMULTICANOPY_PAIRFIX3_20261124_US-SPR_ICB1850CNRDCTCBC_ad_spinup_restart/g00003
case_root=/scratch/hpcl-cli185/zdr/e3sm_cases/SPRMULTICANOPY_PAIRFIX3_20261124_US-SPR_ICB1850CNRDCTCBC_ad_spinup

export OMP_NUM_THREADS=1
export GFORTRAN_UNBUFFERED_ALL=1
export GFORTRAN_UNBUFFERED_PRECONNECTED=1
source "$case_root/.env_mach_specific.sh"
cd "$run_dir"
srun --nodes=1 --ntasks=1 --cpus-per-task=1 "$executable" > e3sm_log.txt 2>&1
