"""Prepare and verify representative OLMT member parameter files before launch."""
from pathlib import Path
import pickle
import sys
import numpy as np
from netCDF4 import Dataset

repo = Path('/projects/hpcl-cli185/proj-shared/zdr/elm-olmt')
sys.path.insert(0, str(repo))
case_names = [
    'SPRMOSS_PHYS512_LOWMOSS_20261112_US-SPR_ICB1850CNRDCTCBC_ad_spinup',
    'SPRMOSS_PHYS512_LOWMOSS_20261112_US-SPR_ICB1850CNPRDCTCBC',
]
parameters = [('flnr', 14), ('flnr', 3), ('br_mr_pft', 14),
              ('br_mr_pft', 18), ('br_mr_pft', 3)]
for name in case_names:
    with (repo/'pklfiles'/(name+'.pkl')).open('rb') as f:
        case = pickle.load(f)
    assert case.nsamples == 512
    assert case.np_ensemble == 512
    assert case.np == 1
    assert case.samples.shape == (5, 512), case.samples.shape
    print(f'{name}: nsamples={case.nsamples} np_ensemble={case.np_ensemble} np={case.np} npernode={case.npernode}')
    for member in (1, 512):
        case.ensemble_copy(member, clean=True)
        member_dir = Path(case.rundir_UQ)/f'g{member:05d}'
        paramfile = member_dir/f'clm_params_{member:05d}.nc'
        with Dataset(paramfile, 'r') as ds:
            actual = np.asarray([float(ds[var][pft]) for var, pft in parameters])
        expected = np.asarray(case.samples[:, member-1], dtype=float)
        np.testing.assert_allclose(actual, expected, rtol=1e-13, atol=1e-18)
        print(f'  g{member:05d}: paramfile={paramfile}; values='+' '.join(f'{x:.17g}' for x in actual))
