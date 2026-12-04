"""Regenerate unsubmitted ensemble wrappers/pkls after CIME 128-core override."""
from pathlib import Path
import os
import pickle
import sys

repo = Path('/projects/hpcl-cli185/proj-shared/zdr/elm-olmt')
sys.path.insert(0, str(repo))
case_names = [
    'SPRMOSS_PHYS512_LOWMOSS_20261112_US-SPR_ICB1850CNRDCTCBC_ad_spinup',
    'SPRMOSS_PHYS512_LOWMOSS_20261112_US-SPR_ICB1850CNPRDCTCBC',
]
for name in case_names:
    pkl_path = repo/'pklfiles'/(name+'.pkl')
    with pkl_path.open('rb') as f:
        case = pickle.load(f)
    os.chdir(case.casedir)
    max_tasks = int(case.xmlquery('MAX_TASKS_PER_NODE'))
    max_mpi = int(case.xmlquery('MAX_MPITASKS_PER_NODE'))
    assert max_tasks == 128 and max_mpi == 128, (name, max_tasks, max_mpi)
    assert case.nsamples == 512 and case.np_ensemble == 512 and case.np == 1
    case.project = 'hpcl-cli185'
    scripts = case.create_ensemble_script()
    assert len(scripts) == 1
    script = Path(scripts[0])
    text = script.read_text()
    assert '#SBATCH -N 4' in text
    assert '#SBATCH --ntasks-per-node=128' in text
    assert '#SBATCH --exclusive' in text
    assert f'--case {name}' in text
    for pkl_out in (pkl_path, Path(case.casedir)/(name+'.pkl')):
        with pkl_out.open('wb') as f:
            pickle.dump(case, f)
    print(f'{name}: MAX_TASKS_PER_NODE={max_tasks} MAX_MPITASKS_PER_NODE={max_mpi} '
          f'np_ensemble={case.np_ensemble} np={case.np}; script={script}')
    submit_args = case.slurm_submit_args()
    assert '--account=hpcl-cli185' in submit_args, submit_args
    print('  '+submit_args.__repr__())
