"""Generate the 512-member Pathfinder SPRUCE SP peat-hydrology screen.

Six independent Sobol coordinates map to eight ELM parameter entries. The
three vascular mbbopt values always share one multiplier.
"""

from pathlib import Path

import numpy as np
from netCDF4 import Dataset
from scipy.stats import qmc


ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
BASE_FILE = ROOT / "parameter_files/clm_params_SPRUCE_SP_elm_retention_base_20261103.nc"
PFTS = (3, 5, 14)
PARAMETERS = (
    # Name, lower, upper, sampling transform.
    ("peat_hydraulic_b_surface", 2.5, 6.0, "linear"),
    ("peat_hydraulic_b_max", 8.0, 14.0, "linear"),
    ("peat_hydraulic_sucsat_surface", 5.0, 30.0, "log"),
    ("peat_hydraulic_sucsat_deep", 5.0, 120.0, "log"),
    ("vascular_mbbopt_factor", 0.75, 2.0, "linear"),
    ("surface_runoff_factor", 0.5, 4.0, "log"),
)
BEST_LOCAL_RETENTION = (3.82828226313, 10.1537917908, 14.3342222256, 30.3845948875)


def main() -> None:
    with Dataset(BASE_FILE) as dataset:
        baseline_retention = np.array([
            float(dataset.variables[name][:]) for name, *_ in PARAMETERS[:4]
        ])
        baseline_mbbopt = np.array(dataset.variables["mbbopt"][list(PFTS)], dtype=float)
        baseline_runoff = float(dataset.variables["qflx_h2osfc_surfrate"][:])

    points = qmc.Sobol(d=len(PARAMETERS), scramble=True, seed=20261103).random_base2(m=9)
    for column, (_, lower, upper, transform) in enumerate(PARAMETERS):
        if transform == "log":
            points[:, column] = np.exp(np.log(lower) + points[:, column] * np.log(upper / lower))
        else:
            points[:, column] = lower + points[:, column] * (upper - lower)
    # Named controls make comparisons with the local 32-member screen direct.
    points[0, :] = (*baseline_retention, 1.0, 1.0)
    points[1, :] = (*BEST_LOCAL_RETENTION, 1.0, 1.0)
    points[2, :] = (*BEST_LOCAL_RETENTION, 1.5, 2.0)

    samples = np.column_stack((
        points[:, :4],
        points[:, 4, None] * baseline_mbbopt[None, :],
        points[:, 5] * baseline_runoff,
    ))
    sample_file = HERE / "samples_SPRUCE_SP_elm_retention_hydro512_20261103.txt"
    parm_file = HERE / "parm_list_SPRUCE_SP_elm_retention_hydro512_20261103.txt"
    np.savetxt(sample_file, samples, fmt="%.12g")

    entries = [(name, 0, lower, upper) for name, lower, upper, _ in PARAMETERS[:4]]
    entries.extend(("mbbopt", pft, base * 0.75, base * 2.0)
                   for pft, base in zip(PFTS, baseline_mbbopt))
    entries.append(("qflx_h2osfc_surfrate", 0, baseline_runoff * 0.5,
                    baseline_runoff * 4.0))
    parm_file.write_text(
        "# ELM parameter, zero-based PFT index (0 for scalar), lower, upper.\n"
        "# mbbopt PFTs 3/5/14 use a shared factor; runoff factor multiplies the base coefficient.\n"
        + "".join(f"{name} {index} {lower:.12g} {upper:.12g}\n"
                  for name, index, lower, upper in entries)
    )
    print(f"Wrote {len(samples)} members, {len(entries)} ELM parameter entries")
    print(f"Samples: {sample_file}")
    print(f"Parameter list: {parm_file}")


if __name__ == "__main__":
    main()
