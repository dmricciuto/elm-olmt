"""Verify generated fen topounit moss fraction in both setup surfaces."""
from pathlib import Path
import numpy as np
from netCDF4 import Dataset

paths = [
    Path('/scratch/hpcl-cli185/zdr/e3sm_run/SPRMOSS_PHYS512_LOWMOSS_20261112_US-SPR_ICB1850CNRDCTCBC_ad_spinup/run/surfdata.nc'),
    Path('/scratch/hpcl-cli185/zdr/e3sm_run/SPRMOSS_PHYS512_LOWMOSS_20261112_US-SPR_ICB1850CNPRDCTCBC/run/surfdata.nc'),
]
for path in paths:
    with Dataset(path) as ds:
        var = ds['PCT_NAT_PFT']
        assert 'topounit' in var.dimensions and 'natpft' in var.dimensions
        idx = [slice(None)] * var.ndim
        idx[var.dimensions.index('topounit')] = 0
        idx[var.dimensions.index('natpft')] = 18
        moss = np.asarray(var[tuple(idx)], dtype=float)
        idx[var.dimensions.index('natpft')] = 0
        bare = np.asarray(var[tuple(idx)], dtype=float)
        assert np.allclose(moss, 100.0), (path, moss)
        assert np.allclose(bare, 0.0), (path, bare)
        print(f'{path}: fen PCT_NAT_PFT[ topounit=0, natpft=18 ]={moss.tolist()}%; bare={bare.tolist()}%')
