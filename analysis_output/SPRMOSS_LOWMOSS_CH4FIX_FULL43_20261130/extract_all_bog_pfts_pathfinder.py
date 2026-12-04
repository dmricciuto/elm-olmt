#!/usr/bin/env python3
"""Read-only Pathfinder extraction of four hummock PFT TLAI spinup histories."""
import csv, glob, sys
from pathlib import Path
import numpy as np
import xarray as xr
AD_ROOT=Path("/scratch/hpcl-cli185/zdr/e3sm_run/UQ/ensembles/SPRMOSS_PHYS512_LOWMOSS_THINSNOWFIX100AD_20261130_US-SPR_ICB1850CNRDCTCBC_ad_spinup")
FINAL_ROOT=Path("/scratch/hpcl-cli185/zdr/e3sm_run/UQ/ensembles/SPRMOSS_LOWMOSS_CH4FIX_FULL43_20261130_US-SPR_ICB1850CNPRDCTCBC")
AD_PREFIX="SPRMOSS_PHYS512_LOWMOSS_THINSNOWFIX100AD_20261130_US-SPR_ICB1850CNRDCTCBC_ad_spinup"
FINAL_PREFIX="SPRMOSS_LOWMOSS_CH4FIX_FULL43_20261130_US-SPR_ICB1850CNPRDCTCBC"
SOURCE_AD={'g00001': 'g00007', 'g00002': 'g00008', 'g00003': 'g00020', 'g00004': 'g00021', 'g00005': 'g00029', 'g00006': 'g00038', 'g00007': 'g00040', 'g00008': 'g00046', 'g00009': 'g00052', 'g00010': 'g00076', 'g00011': 'g00113', 'g00012': 'g00120', 'g00013': 'g00162', 'g00014': 'g00182', 'g00015': 'g00196', 'g00016': 'g00218', 'g00017': 'g00219', 'g00018': 'g00250', 'g00019': 'g00253', 'g00020': 'g00264', 'g00021': 'g00265', 'g00022': 'g00298', 'g00023': 'g00301', 'g00024': 'g00325', 'g00025': 'g00326', 'g00026': 'g00328', 'g00027': 'g00341', 'g00028': 'g00343', 'g00029': 'g00345', 'g00030': 'g00350', 'g00031': 'g00366', 'g00032': 'g00367', 'g00033': 'g00372', 'g00034': 'g00378', 'g00035': 'g00384', 'g00036': 'g00398', 'g00037': 'g00410', 'g00038': 'g00435', 'g00039': 'g00444', 'g00040': 'g00465', 'g00041': 'g00467', 'g00042': 'g00479', 'g00043': 'g00501'}
PFTS={3:"Evergreen tree",5:"Deciduous tree",14:"Shrub",18:"Moss overlay"}
TOPO=3  # bog hummock, matching the reference hummock-moss figure

def decimal_year(d):
    return d.year + ((d.dayofyr-1) + d.hour/24.0 + d.minute/1440.0 + d.second/86400.0)/365.0

def elapsed(ds, it):
    b=ds["time_bounds"].values[it]
    mid=decimal_year(b[0]) + (decimal_year(b[1])-decimal_year(b[0]))/2
    return max(0.0, mid-1.0)

def pft_tlai(ds, it, pft):
    types=np.asarray(ds["pfts1d_itype_veg"].values).reshape(-1)
    topos=np.asarray(ds["pfts1d_topounit"].values).reshape(-1)
    if pft==18:
        active=np.asarray(ds["pfts1d_bgc_active"].values).reshape(-1).astype(bool)
        weights=np.asarray(ds["pfts1d_bgc_wtcol"].values,dtype=float).reshape(-1)
    else:
        active=np.asarray(ds["pfts1d_active"].values).reshape(-1).astype(bool)
        weights=np.asarray(ds["pfts1d_wtcol"].values,dtype=float).reshape(-1)
    vals=np.asarray(ds["TLAI"].isel(time=it).values,dtype=float).reshape(-1)
    use=(types==pft)&(topos==TOPO)&active&np.isfinite(vals)&np.isfinite(weights)&(weights>0)
    if not np.any(use):
        return np.nan
    return float(np.average(vals[use],weights=weights[use]))

writer=csv.DictWriter(sys.stdout,fieldnames=["member","source_ad_member","phase","spinup_elapsed_year","topounit","pft_id","pft_name","TLAI","source_file"])
writer.writeheader()
terminal=0
for member in sorted(SOURCE_AD):
    ad_member=SOURCE_AD[member]
    ad_dir=AD_ROOT/ad_member
    ad_files=sorted(ad_dir.glob(f"{AD_PREFIX}.elm.h1.*.nc"))
    if not ad_files:
        print(f"missing AD history for {member} mapped to {ad_member}",file=sys.stderr)
    for path in ad_files:
        with xr.open_dataset(path,decode_times=True) as ds:
            for it in range(ds.sizes.get("time",0)):
                x=elapsed(ds,it)
                for pft,name in PFTS.items():
                    val=pft_tlai(ds,it,pft)
                    writer.writerow(dict(member=member,source_ad_member=ad_member,phase="AD",spinup_elapsed_year=f"{x:.8f}",topounit="bog_hummock",pft_id=pft,pft_name=name,TLAI="" if not np.isfinite(val) else f"{val:.9g}",source_file=path.name))
    final_dir=FINAL_ROOT/member
    final_files=sorted(final_dir.glob(f"{FINAL_PREFIX}.elm.h1.*.nc"))
    has_terminal=False
    for path in final_files:
        with xr.open_dataset(path,decode_times=True) as ds:
            for it in range(ds.sizes.get("time",0)):
                x=100.0+elapsed(ds,it)
                if x>=199.0:
                    has_terminal=True
                for pft,name in PFTS.items():
                    val=pft_tlai(ds,it,pft)
                    writer.writerow(dict(member=member,source_ad_member=ad_member,phase="Final",spinup_elapsed_year=f"{x:.8f}",topounit="bog_hummock",pft_id=pft,pft_name=name,TLAI="" if not np.isfinite(val) else f"{val:.9g}",source_file=path.name))
    terminal+=int(has_terminal)
print(f"AD files mapped={len(SOURCE_AD)}; final members with terminal h1={terminal}/43",file=sys.stderr)
