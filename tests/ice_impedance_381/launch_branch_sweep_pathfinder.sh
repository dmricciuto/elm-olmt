#!/usr/bin/env bash
# Full CIME branch sensitivity from the verified member-381 2021-10-01 state.
set -euo pipefail

model_root=/projects/hpcl-cli185/proj-shared/zdr/E3SM-Peatlands-Microbe
case_root=/scratch/hpcl-cli185/zdr/e3sm_cases
run_root=/scratch/hpcl-cli185/zdr/e3sm_run
python_bin=/projects/hpcl-cli185/proj-shared/zdr/conda/envs/OLMT_pf/bin/python
parent=SPRSPWT381_OCT2021_20261028_US-SPR_ICBELMBC
parent_run=${run_root}/${parent}/run
test -s "${parent_run}/${parent}.elm.r.2021-10-01-00000.nc"
test -s "${parent_run}/${parent}.cpl.r.2021-10-01-00000.nc"

for spec in 1000:10 1200:12; do
    label=${spec%%:*}
    exponent=${spec#*:}
    name=SPRSPWT381_BRANCH${label}_20261028_US-SPR_ICBELMBC
    case_dir=${case_root}/${name}
    run_dir=${run_root}/${name}/run
    test ! -e "${case_dir}"
    test ! -e "${run_dir}"
    "${model_root}/cime/scripts/create_clone" \
        --clone "${case_root}/${parent}" --case "${case_dir}" --keepexe
    mkdir -p "${run_dir}"
    cp -p "${parent_run}/domain.nc" "${parent_run}/surfdata.nc" \
        "${parent_run}/CNP_parameters.nc" "${parent_run}/clm_params.nc" \
        "${parent_run}/rpointer.drv" "${parent_run}/rpointer.lnd" \
        "${parent_run}/${parent}.elm.r.2021-10-01-00000.nc" \
        "${parent_run}/${parent}.cpl.r.2021-10-01-00000.nc" "${run_dir}/"
    "${python_bin}" -c 'import netCDF4,sys; p,v=sys.argv[1:]; d=netCDF4.Dataset(p,"a"); d.variables["soil_ice_impedance_exponent"][:]=float(v); d.close()' \
        "${run_dir}/clm_params.nc" "${exponent}"
    cd "${case_dir}"
    ./xmlchange "RUNDIR=${run_dir},RUN_TYPE=branch,RUN_REFCASE=${parent},RUN_REFDATE=2021-10-01,RUN_STARTDATE=2021-10-01,STOP_OPTION=nmonths,STOP_N=9,REST_OPTION=end,CONTINUE_RUN=FALSE,GET_REFCASE=FALSE"
    PARENT_RUN=${parent_run} NEW_RUN=${run_dir} "${python_bin}" -c \
        'import os,pathlib; p=pathlib.Path("user_nl_elm"); s=p.read_text(); s=s.replace(os.environ["PARENT_RUN"],os.environ["NEW_RUN"]); lines=s.splitlines(); lines=[line for line in lines if not line.lstrip().startswith("finidat =")]; p.write_text("\n".join(lines)+"\n")'
    ./case.setup
    ./preview_namelists
    grep -F "paramfile = '${run_dir}/clm_params.nc'" "${run_dir}/lnd_in"
    echo "Submitting ${name} with soil_ice_impedance_exponent=${exponent}"
    # CIME's case-local Git bookkeeping can race a very short job. Slurm may
    # accept and finish it before case.submit returns; inspect CaseStatus after.
    ./case.submit || echo "Check CaseStatus for ${name}: case.submit returned nonzero" >&2
done
