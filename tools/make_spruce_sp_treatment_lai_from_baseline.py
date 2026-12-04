#!/usr/bin/env python3
"""Apply existing SPRUCE shrub and moss treatment responses to a newer SP LAI baseline."""

import argparse
from pathlib import Path
import shutil

import numpy as np
from netCDF4 import Dataset, num2date


TREATMENTS = ('TAMB', 'T0.00', 'T2.25', 'T4.50', 'T6.75', 'T9.00')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--baseline', type=Path, required=True)
    parser.add_argument('--legacy-dir', type=Path, required=True)
    parser.add_argument('--output-dir', type=Path, required=True)
    parser.add_argument('--tag', required=True)
    args = parser.parse_args()

    args.output_dir.mkdir(parents=True, exist_ok=True)
    with Dataset(args.baseline) as base, Dataset(args.legacy_dir / 'SPRUCE_SP_LAI_T0.00.nc') as control:
        dates = num2date(base.variables['time'][:],
                         base.variables['time'].units,
                         calendar=base.variables['time'].calendar)
        if len(dates) != len(control.dimensions['time']):
            raise ValueError('Baseline and treatment streams have different time lengths')
        for name in TREATMENTS:
            source = args.legacy_dir / f'SPRUCE_SP_LAI_{name}.nc'
            output = args.output_dir / f'SPRUCE_SP_LAI_{name}_{args.tag}.nc'
            if output.exists():
                raise FileExistsError(output)
            shutil.copy2(args.baseline, output)
            with Dataset(source) as treatment, Dataset(output, 'a') as result:
                if not np.array_equal(treatment.variables['time'][:],
                                      control.variables['time'][:]):
                    raise ValueError(f'Treatment time axis differs: {source}')
                for target, response in (('LAI_14', 'LAI_14'),
                                         ('LAI_18', 'LAI_18'),
                                         ('LAI_MOSS_UNDERSTORY', 'LAI_18')):
                    baseline_values = np.asarray(base.variables[target][:], dtype=float)
                    control_values = np.asarray(control.variables[response][:], dtype=float)
                    treatment_values = np.asarray(treatment.variables[response][:], dtype=float)
                    if np.any(control_values <= 0):
                        raise ValueError(f'Cannot form treatment ratio for {response}')
                    ratio = treatment_values / control_values
                    if name in ('TAMB', 'T0.00') and not np.allclose(ratio, 1):
                        raise ValueError(f'Control stream changes {response}: {source}')
                    for index, date in enumerate(dates):
                        if date.year < 2015 or (date.year == 2015 and date.month < 8):
                            ratio[index] = 1.0
                        elif date.year == 2015 and date.month == 8:
                            ratio[index] = 1.0 + 0.5 * (ratio[index] - 1.0)
                    result.variables[target][:] = baseline_values * ratio
                result.setncattr('treatment_lai_baseline', str(args.baseline))
                result.setncattr('treatment_lai_response_source', str(source))
                result.setncattr('treatment_lai_method',
                                 'Apply legacy PFT14 and PFT18 treatment/control LAI ratios '
                                 'to current baseline shrub, surface moss, and understory moss; '
                                 'half treatment in August 2015, full treatment from September 2015')
            print(output)


if __name__ == '__main__':
    main()
