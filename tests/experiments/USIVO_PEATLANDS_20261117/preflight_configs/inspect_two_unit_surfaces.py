import json
from pathlib import Path
from netCDF4 import Dataset
root=Path('/output/e3sm_cases')
out=[]
for case in sorted(root.glob('USIVO_*_TWO_UNIT_PREFLIGHT_CNAD_20261117_US-Ivo_ICB*cnp_150ad_150final_1850_2006')):
    run=Path('/output/e3sm_run')/case.name/'run'
    surf=run/'surfdata.nc'
    with Dataset(surf) as ds:
        item={'case':case.name,'surface':str(surf),'dims':{k:len(v) for k,v in ds.dimensions.items()},'attrs':{k:str(ds.getncattr(k)) for k in ('topounit_order','topounit_geometry_source') if k in ds.ncattrs()}}
        for name in ('TopounitFracArea','TopounitAveElv','TopounitLateralDist','TopounitIsBog','TopounitPeatDepth'):
            if name in ds.variables: item[name]=ds[name][:].tolist()
        if 'PCT_NAT_PFT' in ds.variables:
            v=ds['PCT_NAT_PFT'][:]
            dims=list(ds['PCT_NAT_PFT'].dimensions)
            item['PCT_NAT_PFT_dims']=dims
            axis=dims.index('natpft')
            item['PFT_area_percent']={str(i):v.take(i,axis=axis).tolist() for i in (14,18,19)}
        out.append(item)
print(json.dumps(out,indent=2))
