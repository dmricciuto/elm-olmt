#!/bin/bash -l
#SBATCH --account=hpcl-cli185
#SBATCH --partition=parallel
#SBATCH --qos=normal
#SBATCH --constraint=PF
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=16
#SBATCH --mem=64g
#SBATCH --time=02:00:00
#SBATCH --job-name=build.multicanopy_diag3
#SBATCH --output=/scratch/hpcl-cli185/zdr/e3sm_cases/SPRMULTICANOPY_FAILURE_DIAG3_20261124_US-SPR_ICB1850CNRDCTCBC_ad_spinup/build.%j.log

set -euo pipefail

case_dir=/scratch/hpcl-cli185/zdr/e3sm_cases/SPRMULTICANOPY_FAILURE_DIAG3_20261124_US-SPR_ICB1850CNRDCTCBC_ad_spinup
cd "$case_dir"
./case.build
