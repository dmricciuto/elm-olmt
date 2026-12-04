import hashlib, json
from pathlib import Path
from netCDF4 import Dataset
root=Path('/output/e3sm_cases')
out=[]
for case in sorted(root.glob('USIVO_*_CNAD_20261117_US-Ivo_*_cnp_150ad_150final_1850_2006')):
    run=Path('/output/e3sm_run')/case.name/'run'
    item={'case':case.name,'run':str(run)}
    lnd=(case/'CaseDocs'/'lnd_in').read_text()
    item['namelist']={}
    for key in ('paramfile','fatmlndfrc','fsurdat','finidat','spinup_state','metdata_type','metdata_bypass','flanduse_timeseries','use_humhol','use_peatland_vertical_transport','use_peatland_compaction_profile','use_jules_peat_hydraulics','use_moss_understory','use_prognostic_moss_water','use_moss_capillary_nutrients','peat_depth'):
        lines=[ln.strip() for ln in lnd.splitlines() if ln.strip().startswith(key+' =')]
        if lines:item['namelist'][key]=lines[-1].split('=',1)[1].strip()
    item['parameter_sha256']=hashlib.sha256((run/'clm_params.nc').read_bytes()).hexdigest()
    xml=(case/'env_run.xml').read_text()
    item['xml']={}
    for key in ('ATM_NCPL','LND_NCPL','RUN_STARTDATE','STOP_N','STOP_OPTION','ATM_DOMAIN_PATH','LND_DOMAIN_PATH'):
        matches=[ln.strip() for ln in xml.splitlines() if f'id="{key}"' in ln]
        item['xml'][key]=matches[0] if matches else None
    for name in ('domain.nc','surfdata.nc'):
        with Dataset(run/name) as ds:
            item.setdefault('netcdf',{})[name]={'dims':{k:len(v) for k,v in ds.dimensions.items()}}
            for key in ('xc','yc','LONGXY','LATIXY'):
                if key in ds.variables:item['netcdf'][name][key]=ds[key][:].tolist()
            if 'PCT_NAT_PFT' in ds.variables:
                v=ds['PCT_NAT_PFT'][:]
                dims=list(ds['PCT_NAT_PFT'].dimensions)
                pft_axis=dims.index('natpft')
                item['netcdf'][name]['PCT_NAT_PFT_dims']=dims
                item['netcdf'][name]['PFTs_13_14_15_18_19']={str(i):[float(v.take(i,axis=pft_axis).min()),float(v.take(i,axis=pft_axis).max())] for i in (13,14,15,18,19)}
    out.append(item)
print(json.dumps(out,indent=2))
