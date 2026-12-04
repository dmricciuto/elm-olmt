#!/usr/bin/env bash
# Branch the verified member-381 replay at 2021-10-01. Run from a login shell
# so Pathfinder's CIME and Slurm modules are available.
set -euo pipefail

model_root=/projects/hpcl-cli185/proj-shared/zdr/E3SM-Peatlands-Microbe
case_root=/scratch/hpcl-cli185/zdr/e3sm_cases
run_root=/scratch/hpcl-cli185/zdr/e3sm_run
python_bin=/projects/hpcl-cli185/proj-shared/zdr/conda/envs/OLMT_pf/bin/python
parent=SPRSPWT381_OCT2021_20261028_US-SPR_ICBELMBC
parent_run=${run_root}/${parent}/run
checkpoint=${parent_run}/${parent}.elm.r.2021-10-01-00000.nc

test -s "${checkpoint}"
test -s "${parent_run}/clm_params.nc"

for spec in 0477:4.77263603359 0800:8 1000:10 1200:12; do
    label=${spec%%:*}
    exponent=${spec#*:}
    name=SPRSPWT381_ICE${label}_20261028_US-SPR_ICBELMBC
    case_dir=${case_root}/${name}
    run_dir=${run_root}/${name}/run

    if [[ ! -d ${case_dir} ]]; then
        "${model_root}/cime/scripts/create_clone" \
            --clone "${case_root}/${parent}" --case "${case_dir}" --keepexe
    fi
    if [[ -e ${run_dir}/lnd_in ]]; then
        echo "Refusing to overwrite an initialized run directory: ${run_dir}" >&2
        exit 1
    fi
    mkdir -p "${run_dir}"
    cp -p "${parent_run}/domain.nc" "${parent_run}/surfdata.nc" \
        "${parent_run}/CNP_parameters.nc" "${parent_run}/clm_params.nc" "${run_dir}/"
    "${python_bin}" -c 'import netCDF4,sys; p,v=sys.argv[1:]; d=netCDF4.Dataset(p,"a"); d.variables["soil_ice_impedance_exponent"][:]=float(v); d.close()' \
        "${run_dir}/clm_params.nc" "${exponent}"

    cd "${case_dir}"
    ./xmlchange "RUNDIR=${run_dir},RUN_STARTDATE=2021-10-01,RUN_REFDATE=2021-10-01,STOP_OPTION=nmonths,STOP_N=9,REST_OPTION=end,CONTINUE_RUN=FALSE"
    PARENT_RUN=${parent_run} NEW_RUN=${run_dir} CHECKPOINT=${checkpoint} \
        "${python_bin}" -c 'import os,pathlib,re; p=pathlib.Path("user_nl_elm"); s=p.read_text(); old="/scratch/hpcl-cli185/zdr/e3sm_run/UQ/ensembles/SPRSPWT512_20261028_US-SPR_ICBELMBC/g00381/SPRSPWT512_20261028_US-SPR_ICBELMBC.elm.r.2015-01-01-00000.nc"; assert s.count(old)==1; s=s.replace(os.environ["PARENT_RUN"],os.environ["NEW_RUN"]).replace(old,os.environ["CHECKPOINT"]); assert s.count(os.environ["CHECKPOINT"])==1; p.write_text(s)'

    ./case.setup
    ./preview_namelists
    grep -F "finidat = '${checkpoint}'" "${run_dir}/lnd_in"
    grep -F "paramfile = '${run_dir}/clm_params.nc'" "${run_dir}/lnd_in"
    echo "Submitting ${name} with soil_ice_impedance_exponent=${exponent}"
    ./case.submit
done
