"""Generate the reproducible 32-member ambient SPRUCE SP hydrology screen."""

from pathlib import Path

import numpy as np
from scipy.stats import qmc


HERE = Path(__file__).resolve().parent
PARAMETERS = (
    # Name, lower, upper, scale.  Peat density targets and acrotelm depth stay fixed.
    ("rsub_top_globalmax_peat", 1.0e-6, 3.0e-5, "log"),
    ("peat_drainage_decay_depth", 0.25, 1.25, "linear"),
    ("peat_hydraulic_hksat_scale", 0.3, 3.0, "log"),
    ("soil_ice_impedance_exponent", 6.0, 12.0, "linear"),
    ("moss_water_hydraulic_conductivity_sat", 0.3, 5.0, "log"),
    ("moss_water_layer_thickness", 0.03, 0.10, "linear"),
    ("moss_water_substrate_rewetting_timescale_days", 0.3, 4.0, "log"),
)
BASELINE = (2.87585115268938e-6, 0.4, 1.0, 8.0, 1.5, 0.05, 1.0)


def main() -> None:
    samples = qmc.Sobol(d=len(PARAMETERS), scramble=True, seed=20261026).random_base2(m=5)
    for col, (_, lower, upper, scale) in enumerate(PARAMETERS):
        if scale == "log":
            samples[:, col] = np.exp(np.log(lower) + samples[:, col] * np.log(upper / lower))
        else:
            samples[:, col] = lower + samples[:, col] * (upper - lower)
    samples[0, :] = BASELINE
    parm_list = HERE / "parm_list_SPRUCE_SP_hydrology_ambient32_20261026.txt"
    sample_file = HERE / "samples_SPRUCE_SP_hydrology_ambient32_20261026.txt"
    parm_list.write_text(
        "# Parameter PFT_index lower upper; index 0 means scalar\n"
        + "".join(f"{name} 0 {lower:.12g} {upper:.12g}\n"
                  for name, lower, upper, _ in PARAMETERS)
    )
    np.savetxt(sample_file, samples, fmt="%.12g")
    print(f"Wrote {len(samples)} members, {len(PARAMETERS)} parameters; member 1 is baseline")


if __name__ == "__main__":
    main()
