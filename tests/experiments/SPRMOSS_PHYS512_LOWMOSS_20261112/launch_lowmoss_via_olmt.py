"""Reuse the reviewed CIME cases and submit the dependent OLMT ensembles."""
from pathlib import Path
import hashlib
import os
import pickle
import subprocess
import sys

repo = Path('/projects/hpcl-cli185/proj-shared/zdr/elm-olmt')
sys.path.insert(0, str(repo))
os.environ['OLMT_PATHFINDER_MULTINODE_CONSTRAINT'] = 'PF'
from model_ELM.ensemble import create_ensemble_script
case_names = [
    'SPRMOSS_PHYS512_LOWMOSS_20261112_US-SPR_ICB1850CNRDCTCBC_ad_spinup',
    'SPRMOSS_PHYS512_LOWMOSS_20261112_US-SPR_ICB1850CNPRDCTCBC',
]
expected_spinup = [(1, "suplphos = 'ALL'"), (0, "suplphos = 'NONE'")]
exe = Path('/scratch/hpcl-cli185/zdr/e3sm_run/SPRMOSS_PHYS1000_20261112_US-SPR_ICB1850CNPRDCTCBC_ad_spinup/bld/e3sm.exe')
expected_exe_sha = '89831849bc391dc7b6b08d0df80a08164fe6ee76ccce262bdf998521f0b09a24'
hash_obj = hashlib.sha256()
with exe.open('rb') as f:
    for chunk in iter(lambda: f.read(1024*1024), b''):
        hash_obj.update(chunk)
assert hash_obj.hexdigest() == expected_exe_sha

active = subprocess.check_output(['squeue', '-u', 'zdr', '-h', '-o', '%j'], text=True)
assert not any('SPRMOSS_PHYS512_LOWMOSS_20261112' in job for job in active.splitlines()), active

cases = []
for i, name in enumerate(case_names):
    with (repo/'pklfiles'/(name+'.pkl')).open('rb') as f:
        case = pickle.load(f)
    case.project = 'hpcl-cli185'
    os.chdir(case.casedir)
    assert case.noslurm is False
    assert case.dobuild is False, 'Refusing to rebuild the existing executable'
    assert case.nsamples == 512 and case.np_ensemble == 512 and case.np == 1
    assert int(case.xmlquery('MAX_TASKS_PER_NODE')) == 128
    assert int(case.xmlquery('MAX_MPITASKS_PER_NODE')) == 128
    assert int(case.xmlquery('ATM_NCPL')) == 24
    assert int(case.xmlquery('LND_NCPL')) == 24
    args = case.slurm_submit_args()
    assert '--account=hpcl-cli185' in args, args
    # Existing EXEROOT is reused; this sets BUILD_COMPLETE and refreshes the
    # effective namelist without invoking case.build.
    case.build_case(clean=False)
    lnd_in = (Path(case.casedir)/'CaseDocs/lnd_in').read_text()
    state, phosphorus = expected_spinup[i]
    assert f'spinup_state = {state}' in lnd_in
    assert phosphorus in lnd_in
    assert 'bog_tree_gap_fraction = 0.25' in lnd_in
    assert 'use_shared_bog_tree_moss_shading = .true.' in lnd_in
    assert 'use_shared_bog_shrub_moss_shading = .true.' in lnd_in
    assert 'hist_nhtfrq = -8760,-8760' in lnd_in
    assert 'hist_mfilt = 200,200' in lnd_in
    # OLMT recreates the script during submit_case; preflight the same generator.
    create_ensemble_script(case)
    script = Path(case.casedir)/'case.submit_ensemble'
    script_text = script.read_text()
    assert '#SBATCH -N 4' in script_text
    assert '#SBATCH --ntasks-per-node=128' in script_text
    assert '#SBATCH --exclusive' in script_text
    assert '#SBATCH --constraint=PF' in script_text
    cases.append(case)
    print(f'PRECHECK {name}: reuse_exe={exe} sha256={expected_exe_sha} '
          f'np_ensemble={case.np_ensemble} np={case.np} nodes=4 tasks_per_node=128 '
          f'project=hpcl-cli185', flush=True)

ad_job = cases[0].submit_case(ensemble=True)
assert int(ad_job) > 0, ad_job
print(f'AD_JOB={ad_job}', flush=True)
final_job = cases[1].submit_case(depend=int(ad_job), ensemble=True)
assert int(final_job) > 0, final_job
print(f'FINAL_JOB={final_job} DEPENDENCY=afterok:{ad_job}', flush=True)
for job in (ad_job, final_job):
    try:
        print(subprocess.check_output(['scontrol', 'show', 'job', str(job)], text=True).strip(), flush=True)
    except Exception as exc:
        print(f'Could not query job {job}: {exc}', flush=True)
