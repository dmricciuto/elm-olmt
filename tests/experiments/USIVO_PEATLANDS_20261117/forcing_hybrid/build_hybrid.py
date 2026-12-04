#!/usr/bin/env python3
"""Build US-Ivo 2004-2006 hourly hybrid CPL_BYPASS forcing and audit."""
import csv, hashlib, json, zipfile, io
from pathlib import Path
import numpy as np
import pandas as pd
from netCDF4 import Dataset

HERE=Path(__file__).resolve().parent
ZIP=Path(__file__).resolve().parents[1]/'forcing_preflight'/'AMF_US-Ivo_BASE-BADM_4-5.zip'
OBSNAME='AMF_US-Ivo_BASE_HH_4-5.csv'
GSWP=HERE/'gswp3_cell_2004_2006.csv'
OUT=HERE/'all_hourly.nc'; AUD=HERE/'hybrid_audit.nc'
VARS=['TBOT','QBOT','WIND','PSRF','FSDS','FLDS','PRECTmms']

with zipfile.ZipFile(ZIP) as z:
    with z.open(OBSNAME) as f:
        lines=io.StringIO(f.read().decode('utf-8-sig'))
        frame=pd.read_csv(lines, comment='#')
frame.index=pd.to_datetime(frame.TIMESTAMP_START.astype(str),format='%Y%m%d%H%M',errors='coerce')
frame=frame.loc[~frame.index.isna()]
def num(name):
    x=pd.to_numeric(frame[name],errors='coerce').replace([-9999,-999,-6999],np.nan)
    return x
# Physical quality filters, retained observations are never replaced.
raw={
 'TBOT':num('TA').where(lambda x:x.between(-70,55))+273.15,
 'WIND':num('WS').where(lambda x:x.between(0,60)),
 'PSRF':num('PA').where(lambda x:x.between(50,110))*1000,
 # Slight supersaturation from the RH probe and small negative nighttime
 # shortwave offsets are retained as valid measurements then bounded physically.
 'RH':num('RH').where(lambda x:x.between(0,105)).clip(upper=100),
 'FSDS':num('SW_IN').where(lambda x:x.between(-50,1500)).clip(lower=0),
 'FLDS':num('LW_IN').where(lambda x:x.between(0,800)),
 'Pmm':num('P').where(lambda x:x.between(0,300)),
}
obs=pd.DataFrame(raw,index=frame.index)
# Aggregate HH states/radiation by mean, precipitation by sum to hourly mm.
local_hour=pd.DataFrame()
hh_counts=obs.resample('h').count()
for v in ['TBOT','WIND','PSRF','RH','FSDS','FLDS']:
    local_hour[v]=obs[v].resample('h').mean().where(hh_counts[v].eq(2))
local_hour['Pmm']=obs.Pmm.resample('h').sum(min_count=2).where(hh_counts.Pmm.eq(2))
local_hour['PRECTmms']=local_hour.Pmm/3600
# AmeriFlux BIF UTC_OFFSET is -9:00 (US-Ivo); local standard timestamps are
# advanced by nine hours to UTC. Build the target after shifting, using adjacent
# source years to retain the UTC boundary hours.
utc_offset=-9
local_hour.index=local_hour.index-pd.Timedelta(hours=utc_offset)
target=pd.date_range('2004-01-01','2006-12-31 23:00',freq='h')
target=target[~((target.month==2)&(target.day==29))]
hour=local_hour.reindex(target)

g=pd.read_csv(GSWP,parse_dates=['time_state','time_solar'])
gstate=g.set_index('time_state')[['TBOT','PSRF','WIND','QBOT','FLDS']].astype(float)
gsolar=g.set_index('time_solar')[['FSDS']].astype(float)
gprec=g.set_index('time_state')[['PRECTmms']].astype(float)
# Convert source 3-hour records to hourly centers. States interpolate linearly;
# solar and precipitation are interval values (left-held; no interpolation).
model_index=hour.index+pd.Timedelta(minutes=30)
state=gstate.reindex(gstate.index.union(model_index)).sort_index().interpolate(method='time').reindex(model_index)
solar=gsolar.reindex(gsolar.index.union(model_index)).sort_index().ffill().reindex(model_index)
precip=gprec.reindex(gprec.index.union(model_index)).sort_index().ffill().reindex(model_index)
gs=pd.DataFrame(index=hour.index)
for v in ['TBOT','PSRF','WIND','QBOT','FLDS']: gs[v]=state[v].to_numpy()
gs['FSDS']=solar.FSDS.to_numpy(); gs['PRECTmms']=precip.PRECTmms.to_numpy()
# Bias correction from paired, valid BASE/GSWP overlap. Additive mean correction
# for state/radiation/wind; multiplicative total correction for precipitation.
bc={}; overlap={}
for v in ['TBOT','PSRF','WIND','FSDS','FLDS']:
    pair=hour[v].notna() & np.isfinite(gs[v])
    if pair.sum()<100: raise ValueError(f'Insufficient overlap for {v}: {pair.sum()}')
    delta=float((hour.loc[pair,v]-gs.loc[pair,v]).mean()); bc[v]={'method':'additive overlap mean','offset':delta,'n':int(pair.sum())}
    gs[v]=(gs[v]+delta).clip(lower=0 if v in ('FSDS','FLDS','WIND') else None)
pair=hour.PRECTmms.notna() & np.isfinite(gs.PRECTmms)
den=float(gs.loc[pair,'PRECTmms'].sum()); num=float(hour.loc[pair,'PRECTmms'].sum())
factor=num/den if den>0 else 1.0
bc['PRECTmms']={'method':'ratio of overlap totals','factor':factor,'n':int(pair.sum()),'overlap_obs_mm':num*3600,'overlap_gswp_mm':den*3600}
gs['PRECTmms']=(gs.PRECTmms*factor).clip(lower=0)
# Preserve good BASE values, fill all other hours with bias-corrected GSWP3.
result=pd.DataFrame(index=hour.index); masks={}
for v in ['TBOT','PSRF','WIND','FSDS','FLDS','PRECTmms']:
    obsname=v
    ov=hour[obsname] if obsname in hour else pd.Series(np.nan,index=hour.index)
    valid=ov.notna() & np.isfinite(ov)
    result[v]=ov.where(valid,gs[v])
    masks[v]=(~valid).astype('u1').to_numpy()
# Derive specific humidity for BASE-filled values from T/RH/P; keep GSWP QBOT
# in fill hours. Saturation vapor pressure in Pa (Magnus formulation).
tc=result.TBOT-273.15
es=611.2*np.exp(17.67*tc/(tc+243.5))
vapor=(es*hour.RH/100).clip(lower=0)
vapor=np.minimum(vapor,0.99*result.PSRF)
qobs=0.622*vapor/(result.PSRF-0.378*vapor)
rhvalid=hour.RH.notna() & masks['TBOT'].astype(bool).__invert__() & masks['PSRF'].astype(bool).__invert__()
result['QBOT']=gs.QBOT.to_numpy(); result.loc[rhvalid,'QBOT']=qobs.loc[rhvalid]
masks['QBOT']=(~rhvalid).astype('u1').to_numpy()
# No leap days (noleap), consistently applied after converting BASE to UTC.
idx=pd.date_range('2004-01-01','2006-12-31 23:00',freq='h')
idx=idx[~((idx.month==2)&(idx.day==29))]
result=result.reindex(idx); masks={k:pd.Series(v,index=hour.index).reindex(idx).to_numpy('u1') for k,v in masks.items()}
if len(idx)!=26280: raise ValueError(f'Expected 26280 hours, got {len(idx)}')
for v in VARS:
    a=result[v].to_numpy(float)
    if not np.isfinite(a).all(): raise ValueError(f'Nonfinite {v}')
    bounds={'TBOT':(180,350),'QBOT':(0,.1),'WIND':(0,80),'PSRF':(50000,110000),'FSDS':(0,1500),'FLDS':(0,800),'PRECTmms':(0,.2)}[v]
    if a.min()<bounds[0] or a.max()>bounds[1]: raise ValueError(f'{v} range {a.min()}..{a.max()}')
# Writer follows OLMT fluxnet_shuttle_to_olmt packed int16 convention.
units={'TBOT':'K','QBOT':'kg/kg','WIND':'m/s','PSRF':'Pa','FSDS':'W/m2','FLDS':'W/m2','PRECTmms':'kg/m2/s'}
with Dataset(OUT,'w',format='NETCDF4') as ds:
    ds.createDimension('gridcell',1); ds.createDimension('DTIME',len(idx)); ds.createDimension('scalar',1)
    for v in VARS:
        a=result[v].to_numpy('f8'); lo,hi=float(a.min()),float(a.max()); off=(lo+hi)/2; scale=(hi-lo)/65000 if hi>lo else 1
        q=np.rint((a-off)/scale).astype('i2')
        x=ds.createVariable(v,'i2',('gridcell','DTIME'),zlib=True,complevel=2,fill_value=np.int16(-32768)); x.set_auto_maskandscale(False); x[0,:]=q
        x.scale_factor=scale; x.add_offset=off; x.units=units[v]; x.mode='time-dependent'
    # Height is ancillary to the requested meteorology. The supplied BASE ZIP
    # omits BIFVARINFO; follow write_elm_met.bypass_format's documented 10 m
    # default rather than inferring a tower height from canopy height.
    z=ds.createVariable('ZBOT','f4',('gridcell','DTIME')); z[:]=10.0; z.units='m'; z.mode='time-dependent'
    t=ds.createVariable('DTIME','f8',('DTIME',)); t[:]=(np.arange(len(idx))+.5)/24; t.units='days since 2004-01-01 00:00:00'; t.calendar='noleap'; t.time_basis='UTC'
    ds.createVariable('LONGXY','f8',('gridcell',))[:]=-155.75; ds.createVariable('LATIXY','f8',('gridcell',))[:]=68.25
    for n,x in [('EDGEE',-155.7),('EDGEW',-155.8),('EDGEN',68.3),('EDGES',68.2)]: ds.createVariable(n,'f4',('scalar',))[:]=x
    ds.createVariable('start_year','i4',('scalar',))[:]=2004; ds.createVariable('end_year','i4',('scalar',))[:]=2006
    ds.source='AmeriFlux BASE US-Ivo and GSWP3 monthly original grids; see README.md'
    ds.forcing_time_basis='UTC; AmeriFlux local standard timestamps shifted +9h per BIF UTC_OFFSET=-9'
# Audit contains exactly the model variables plus source flags (0=BASE, 1=GSWP fill).
with Dataset(AUD,'w') as ds:
    ds.createDimension('time',len(idx)); t=ds.createVariable('time','f8',('time',)); t[:]=np.arange(len(idx))+.5; t.units='hours since 2004-01-01 00:00:00'; t.calendar='noleap'
    for v in VARS:
        x=ds.createVariable(v,'f8',('time',),zlib=True); x[:]=result[v].to_numpy(); x.units=units[v]
        m=ds.createVariable(v+'_source','u1',('time',),zlib=True); m[:]=masks[v]; m.flag_values=np.array([0,1],dtype='u1'); m.flag_meanings='BASE GSWP3'
    ds.bias_correction_json=json.dumps(bc,sort_keys=True)
# Post-write packed checks and source/fill fractions.
with Dataset(OUT) as ds:
    for v in VARS:
        x=ds[v]
        if x.dtype!=np.dtype('int16') or not hasattr(x,'scale_factor') or not hasattr(x,'add_offset'): raise ValueError('Packing failure '+v)
        x.set_auto_maskandscale(False); packed=np.asarray(x[0,:],dtype='i2')
        if len(packed)!=26280 or (packed==-32768).any(): raise ValueError('Coverage/fill failure '+v)
        unpacked=packed*x.scale_factor+x.add_offset
        if not np.isfinite(unpacked).all(): raise ValueError('Packed nonfinite '+v)
# Reports.
checks=[]
for p in [ZIP,GSWP,OUT,AUD,HERE/'validation.json',HERE/'extraction_manifest.json',HERE/'extract_gswp3_cell.py',HERE/'build_hybrid.py']:
    h=hashlib.sha256(p.read_bytes()).hexdigest(); checks.append(f'{h}  {p}')
(HERE/'checksums.sha256').write_text('\n'.join(checks)+'\n')
summary={'hours':len(idx),'start':str(idx[0]),'end':str(idx[-1]),'bias_correction':bc,'variables':{v:{'min':float(result[v].min()),'max':float(result[v].max()),'fill_fraction':float(masks[v].mean()),'obs_count':int((masks[v]==0).sum()),'fill_count':int((masks[v]==1).sum())} for v in VARS},'precip_total_mm':float(result.PRECTmms.sum()*3600),'precip_obs_total_mm':float(hour.Pmm.sum(min_count=1)),'precip_gswp_fill_total_mm':float((result.PRECTmms[masks['PRECTmms']==1].sum())*3600)}
(HERE/'validation.json').write_text(json.dumps(summary,indent=2)+'\n')
print(json.dumps(summary,indent=2))
