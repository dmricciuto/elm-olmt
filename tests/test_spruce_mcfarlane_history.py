import configparser
import re
import tempfile
import unittest
from pathlib import Path

from netCDF4 import Dataset

from olmt_diagnostics.plot_spruce_mcfarlane_profiles import (
    CARBON_POOLS,
    ROOT_C_POOLS,
    _nitrogen_name,
    read_model_profiles,
)


class SpruceMcFarlaneHistoryTest(unittest.TestCase):
    def test_standard_configs_request_complete_peat_profiles(self):
        repository = Path(__file__).resolve().parents[1]
        required = {
            *(pool + "_col" for pool in CARBON_POOLS),
            *(_nitrogen_name(pool) + "_col" for pool in CARBON_POOLS),
            *("C14_" + pool + "_col" for pool in CARBON_POOLS),
            *(pool + "_pft" for pool in ROOT_C_POOLS),
        }
        for name in (
            "config_files/SPRUCE_microbe_20260924.cfg",
            "tests/config_files/SPRUCE_microbe_consistent_full_20261023.cfg",
        ):
            with self.subTest(config=name):
                configuration = configparser.ConfigParser(interpolation=None)
                self.assertTrue(configuration.read(repository / name))
                variables = set(re.findall(
                    r"'([^']+)'", configuration["postprocessing"]["variables"]
                ))
                self.assertFalse(required - variables, sorted(required - variables))
                self.assertEqual(configuration["case_options"]["use_c14"], ".true.")
                self.assertIn("atm_c14_filename", configuration["case_options"])

    def test_incomplete_history_fails_instead_of_plotting_dom_as_bulk_peat(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "case.elm.h1.2024-01-01-00000.nc"
            with Dataset(path, "w") as dataset:
                dataset.createDimension("time", 1)
                dataset.createDimension("levdcmp", 1)
                dataset.createDimension("column", 1)
                variable = dataset.createVariable(
                    "DOMC_vr", "f8", ("time", "levdcmp", "column")
                )
                variable[:] = 1.0
            with self.assertRaisesRegex(RuntimeError, "Incomplete McFarlane history"):
                read_model_profiles(str(path), require_complete_history=True)


if __name__ == "__main__":
    unittest.main()
