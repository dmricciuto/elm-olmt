#!/usr/bin/env python3
"""Create a SPRUCE SP stream with LAI 3 for the three peatland vascular PFTs.

The standard 17-PFT SPRUCE surface still uses the original indices: boreal
evergreen tree 2, boreal deciduous tree 3, and boreal deciduous shrub 11.
The peatland parameter file uses 3, 5, and 14 for their corresponding PFTs.
"""

import argparse
from pathlib import Path
import shutil

import numpy as np
from netCDF4 import Dataset, chartostring


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-stream', type=Path, required=True)
    parser.add_argument('--surface', type=Path, required=True)
    parser.add_argument('--paramfile', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--peak-lai', type=float, default=3.0)
    args = parser.parse_args()

    if args.peak_lai <= 0:
        raise ValueError('peak-lai must be positive')
    with Dataset(args.paramfile) as ds:
        names = [str(s).strip() for s in chartostring(ds.variables['pftname'][:])]
        for p, expected in [(3, 'evergreen'), (5, 'deciduous'), (14, 'deciduous')]:
            if 'peatlnd' not in names[p] or expected not in names[p]:
                raise ValueError(f'Unexpected peatland PFT {p}: {names[p]}')

    with Dataset(args.surface) as ds:
        var = ds.variables['MONTHLY_LAI']
        if var.dimensions != ('time', 'lsmpft', 'topounit', 'gridcell'):
            raise ValueError(f'Unexpected MONTHLY_LAI dimensions: {var.dimensions}')
        # Both bog topounits use the same site surface template.
        old = np.ma.filled(var[:, :, 1, 0], 0.0)
        if not np.allclose(old[:, [2, 3, 11]],
                           np.ma.filled(var[:, [2, 3, 11], 2, 0], 0.0)):
            raise ValueError('Bog topounits have different LAI templates')

    args.output.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(args.source_stream, args.output)
    with Dataset(args.output, 'a') as ds:
        ntime = len(ds.dimensions['time'])
        if ntime % 12:
            raise ValueError('Expected whole years of monthly LAI')
        # This stream is for the 100%-host-area understory experiment.
        # The requested peak of 3 is the actual LAI per host patch.
        ds.variables['LAI_3'][:] = np.full((ntime, 1, 1), args.peak_lai)
        for new_pft, old_pft in [(5, 3), (14, 11)]:
            template = old[:, old_pft]
            if template.max() <= 0:
                raise ValueError(f'Zero seasonal template for source PFT {old_pft}')
            seasonal = template / template.max() * args.peak_lai
            ds.variables[f'LAI_{new_pft}'][:] = np.tile(seasonal, ntime // 12)[:, None, None]
        ds.setncattr('peatland_vascular_lai_note',
                     'PFT3 constant LAI 3; PFT5 and PFT14 original 17-PFT '
                     'deciduous phenology normalized to peak LAI 3. '
                     'Existing moss understory LAI retained.')

    with Dataset(args.output) as ds:
        for pft in (3, 5, 14):
            x = np.asarray(ds.variables[f'LAI_{pft}'][:]).reshape(-1)
            print(f'PFT {pft}: first year {np.round(x[:12], 3)}')
            if not np.isclose(x.max(), args.peak_lai):
                raise RuntimeError(f'PFT {pft} peak LAI is not {args.peak_lai}')
        moss = np.asarray(ds.variables['LAI_MOSS_UNDERSTORY'][:])
        if not np.allclose(moss, 1.25):
            raise RuntimeError('Moss understory LAI changed unexpectedly')
        print(args.output)


if __name__ == '__main__':
    main()
