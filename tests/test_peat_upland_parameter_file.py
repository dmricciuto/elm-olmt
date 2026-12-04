import tempfile
import unittest
from pathlib import Path

import netCDF4
import numpy as np

from tools.create_peat_upland_parameter_file import PARAMETERS, create_parameter_file


class PeatUplandParameterFileTest(unittest.TestCase):
    def test_only_selected_scalars_are_split(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            peat, upland, output = (root / name for name in
                                    ("peat.nc", "upland.nc", "mixed.nc"))
            with netCDF4.Dataset(peat, "w") as nc:
                for index, name in enumerate(PARAMETERS):
                    variable = nc.createVariable(name, "f8")
                    variable.assignValue(100.0 + index)
                    variable.units = "test"
                nc.createVariable("unchanged", "f8").assignValue(42.0)
            with netCDF4.Dataset(upland, "w") as nc:
                nc.createDimension("allpfts", 1)
                for index, name in enumerate(PARAMETERS):
                    dimensions = ("allpfts",) if name == "cn_s1" else ()
                    variable = nc.createVariable(name, "f8", dimensions)
                    variable[...] = 10.0 + index

            create_parameter_file(peat, upland, output)

            with netCDF4.Dataset(output) as nc:
                self.assertEqual(nc["unchanged"].getValue(), 42.0)
                self.assertEqual(len(nc.variables), 2 * len(PARAMETERS) + 1)
                for index, name in enumerate(PARAMETERS):
                    self.assertEqual(float(np.asarray(nc[name][:]).ravel()[0]),
                                     10.0 + index)
                    self.assertEqual(float(np.asarray(nc[name + "_peat"][:]).ravel()[0]),
                                     100.0 + index)
                    self.assertEqual(nc[name + "_peat"].units, "test")


if __name__ == "__main__":
    unittest.main()
