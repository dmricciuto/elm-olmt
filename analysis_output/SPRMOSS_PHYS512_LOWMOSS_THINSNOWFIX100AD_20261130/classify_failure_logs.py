#!/usr/bin/env python3
import csv
import glob
import os
import re
import sys

root = "/scratch/hpcl-cli185/zdr/e3sm_run/UQ/ensembles/SPRMOSS_PHYS512_LOWMOSS_THINSNOWFIX100AD_20261130_US-SPR_ICB1850CNRDCTCBC_ad_spinup"
prefix = "SPRMOSS_PHYS512_LOWMOSS_THINSNOWFIX100AD_20261130_US-SPR_ICB1850CNRDCTCBC_ad_spinup"

patterns = [
    ("microbe_methane_transaction", r"revised methane column transaction failed validation"),
    ("ecosystem_carbon_balance", r"column cbalance error"),
    ("snow_water_balance", r"snow balance error"),
    ("longwave_energy_balance", r"longwave energy balance error"),
    ("surface_flux_energy_balance", r"surface flux energy balance error"),
    ("soil_energy_balance", r"soil balance error"),
]

writer = csv.writer(sys.stdout)
writer.writerow(["member", "primary_class", "all_classes", "last_timestep", "decisive_line"])
for number in range(1, 513):
    member = f"g{number:05d}"
    directory = os.path.join(root, member)
    terminal = os.path.join(directory, f"{prefix}.elm.r.0101-01-01-00000.nc")
    if os.path.isfile(terminal):
        continue
    logs = sorted(glob.glob(os.path.join(directory, "lnd.log.*")))
    text = ""
    for log in logs:
        with open(log, "rb") as stream:
            size = os.fstat(stream.fileno()).st_size
            stream.seek(max(0, size - 16 * 1024 * 1024))
            text += stream.read().decode("utf-8", errors="replace")
    classes = [name for name, pattern in patterns if re.search(pattern, text, re.I)]
    primary = classes[0] if classes else "unclassified_abort"
    timesteps = re.findall(r"Beginning timestep\s*:\s*([^\r\n]+)", text)
    decisive = ""
    for line in reversed(text.splitlines()):
        if any(re.search(pattern, line, re.I) for _, pattern in patterns):
            decisive = line.strip()[:1000]
            break
    writer.writerow([member, primary, ";".join(classes), timesteps[-1].strip() if timesteps else "", decisive])
