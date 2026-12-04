"""Sample four ELM organic-peat retention endpoints for an ambient SP screen."""

from pathlib import Path

import numpy as np
from scipy.stats import qmc


HERE = Path(__file__).resolve().parent
PARAMETERS = (
    # Name, lower bound, upper bound, transform.
    ("peat_hydraulic_b_surface", 1.0, 4.0, "linear"),
    ("peat_hydraulic_b_max", 7.0, 14.0, "linear"),
    ("peat_hydraulic_sucsat_surface", 1.0, 20.0, "log"),
    ("peat_hydraulic_sucsat_deep", 5.0, 120.0, "log"),
)
ANCHORS = (
    (2.7, 12.0, 10.3, 10.1),  # Current ELM organic profile.
    (1.0, 9.05, 1.0, 98.2),   # Marcell fit excluding live moss.
)


def main() -> None:
    samples = qmc.Sobol(d=len(PARAMETERS), scramble=True, seed=20261103).random_base2(m=5)
    for column, (_, lower, upper, transform) in enumerate(PARAMETERS):
        if transform == "log":
            samples[:, column] = np.exp(np.log(lower) + samples[:, column] * np.log(upper / lower))
        else:
            samples[:, column] = lower + samples[:, column] * (upper - lower)
    samples[: len(ANCHORS), :] = ANCHORS

    parameter_list = HERE / "parm_list_SPRUCE_SP_elm_retention32_20261103.txt"
    sample_file = HERE / "samples_SPRUCE_SP_elm_retention32_20261103.txt"
    parameter_list.write_text(
        "# Parameter index lower upper; index 0 denotes a scalar. Suction is in mm.\n"
        + "".join(f"{name} 0 {lower:.12g} {upper:.12g}\n"
                  for name, lower, upper, _ in PARAMETERS)
    )
    np.savetxt(sample_file, samples, fmt="%.12g")
    print(f"Wrote {len(samples)} members to {sample_file}")


if __name__ == "__main__":
    main()
