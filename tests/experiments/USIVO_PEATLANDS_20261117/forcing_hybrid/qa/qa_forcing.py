#!/usr/bin/env python3
"""Independent QA for the US-Ivo 2004-2006 hourly hybrid forcing."""
from pathlib import Path
import zipfile, io, json
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from netCDF4 import Dataset, num2date

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
ZIP=ROOT.parent/'forcing_preflight'/'AMF_US-Ivo_BASE-BADM_4-5.zip'
VARS=['TBOT','QBOT','WIND','PSRF','FSDS','FLDS','PRECTmms']
UNITS={'TBOT':'K','QBOT':'kg kg-1','WIND':'m s-1','PSRF':'Pa','FSDS':'W m-2','FLDS':'W m-2','PRECTmms':'kg m-2 s-1'}
COL={'TBOT':'TA','WIND':'WS','PSRF':'PA','RH':'RH','FSDS':'SW_IN','FLDS':'LW_IN','Pmm':'P'}

def load_base():
    with zipfile.ZipFile(ZIP) as z:
        raw=z.read('AMF_US-Ivo_BASE_HH_4-5.csv').decode('utf-8-sig')
    # AmeriFlux metadata comments are skipped. Parse the local standard clock,
    # then move by +9h because BIF UTC_OFFSET is -9.
    f=pd.read_csv(io.StringIO(raw),comment='#')
    ix=pd.to_datetime(f.TIMESTAMP_START.astype(str),format='%Y%m%d%H%M',errors='coerce')
    f.index=ix
    def n(k): return pd.to_numeric(f[k],errors='coerce').replace([-9999,-999,-6999],np.nan)
    vals={
      'TBOT':n('TA').where(lambda x:x.between(-70,55))+273.15,
      'WIND':n('WS').where(lambda x:x.between(0,60)),
      'PSRF':n('PA').where(lambda x:x.between(50,110))*1000,
      'RH':n('RH').where(lambda x:x.between(0,105)).clip(upper=100),
      'FSDS':n('SW_IN').where(lambda x:x.between(-50,1500)).clip(lower=0),
      'FLDS':n('LW_IN').where(lambda x:x.between(0,800)),
      'Pmm':n('P').where(lambda x:x.between(0,300)),
    }
    o=pd.DataFrame(vals,index=ix)
    o=o.loc[~o.index.isna()]
    counts=o.resample('h').count(); h=pd.DataFrame(index=counts.index)
    for v in ['TBOT','WIND','PSRF','RH','FSDS','FLDS']:
        h[v]=o[v].resample('h').mean().where(counts[v].eq(2))
    h['Pmm']=o.Pmm.resample('h').sum(min_count=2).where(counts.Pmm.eq(2)); h['PRECTmms']=h.Pmm/3600
    h.index=h.index+pd.Timedelta(hours=9)
    return h

def longest(mask):
    a=np.asarray(mask,dtype=bool); best=cur=0; end=None
    for i,v in enumerate(a):
        cur=cur+1 if v else 0
        if cur>best: best=cur; end=i
    return (best,end-best+1 if best else None,end if best else None)

def main():
    base=load_base()
    g=pd.read_csv(ROOT/'gswp3_cell_2004_2006.csv',parse_dates=['time_state','time_solar'])
    target=pd.date_range('2004-01-01',periods=26280,freq='h')
    model_index=target+pd.Timedelta(minutes=30)
    gs=pd.DataFrame(index=target)
    for v in ['TBOT','PSRF','WIND','QBOT','FLDS']:
        s=g.set_index('time_state')[v].astype(float)
        gs[v]=s.reindex(s.index.union(model_index)).sort_index().interpolate(method='time').reindex(model_index).to_numpy()
    for v,col in [('FSDS','time_solar'),('PRECTmms','time_state')]:
        s=g.set_index(col)[v].astype(float)
        gs[v]=s.reindex(s.index.union(model_index)).sort_index().ffill().reindex(model_index).to_numpy()
    with open(ROOT/'validation.json') as f: vsummary=json.load(f)
    for v in ['TBOT','FSDS']:
        gs[v]=gs[v]+vsummary['bias_correction'][v]['offset']
    gs['FSDS']=gs.FSDS.clip(lower=0)
    with Dataset(ROOT/'hybrid_audit.nc') as a, Dataset(ROOT/'all_hourly.nc') as p:
        times=pd.date_range('2004-01-01',periods=len(a.dimensions['time']),freq='h')
        assert len(times)==26280
        audit={v:np.asarray(a[v][:],float) for v in VARS}
        src={v:np.asarray(a[v+'_source'][:],dtype='u1') for v in VARS}
        packed={}; quant=[]; checks=[]
        for v in VARS:
            x=p[v]; x.set_auto_maskandscale(False); q=np.asarray(x[0,:],dtype='i2')
            sc=float(x.scale_factor); off=float(x.add_offset); dec=q.astype(float)*sc+off
            e=dec-audit[v]; packed[v]=dec
            quant.append({'variable':v,'units':UNITS[v],'dtype':str(x.dtype),'scale_factor':sc,'add_offset':off,'max_abs_packed_minus_audit':float(np.max(np.abs(e))),'rms_packed_minus_audit':float(np.sqrt(np.mean(e**2))),'half_scale_factor':sc/2,'within_half_scale':bool(np.max(np.abs(e))<=sc/2+1e-12),'fill_code_present':bool(np.any(q==-32768))})
            checks.append(np.max(np.abs(e))<=sc/2+1e-12 and not np.any(q==-32768))
            if x.dtype!=np.dtype('int16') or x.units not in (UNITS[v], {'QBOT':'kg/kg','WIND':'m/s','FSDS':'W/m2','FLDS':'W/m2','PRECTmms':'kg/m2/s'}.get(v,x.units)):
                checks.append(False)
        # Exact metadata/time checks.
        t=p['DTIME']; rawtime=np.asarray(t[:],float)
        expected=pd.date_range('2004-01-01',periods=26280,freq='h')+pd.Timedelta(minutes=30)
        coords={'record_count':len(rawtime),'centers_exact':bool(np.array_equal(rawtime,(np.arange(26280)+.5)/24)),'calendar':t.calendar,'time_units':t.units,'LATIXY':float(p['LATIXY'][0]),'LONGXY':float(p['LONGXY'][0]),'coordinates_correct':bool(float(p['LATIXY'][0])==68.25 and float(p['LONGXY'][0])==-155.75),'ZBOT_m':float(np.asarray(p['ZBOT'][:]).min()),'ZBOT_verified':False}
        # BIF UTC offset applied independently: local base timestamps +9h.
        base=base.reindex(times)
        phase=[]
        for v in ['TBOT','FSDS']:
            for label,series in [('BASE',base[v]),('GSWP3 bias-corrected',gs[v]),('hybrid',pd.Series(audit[v],index=times))]:
                tmp=series.groupby(series.index.hour).mean()
                for hr,val in tmp.items(): phase.append({'kind':'diurnal','variable':v,'series':label,'bin':int(hr),'mean':float(val),'units':UNITS[v]})
            b=base[v].groupby(base.index.month).mean(); h=pd.Series(audit[v],index=times).groupby(times.month).mean()
            for m in range(1,13):
                phase.append({'kind':'monthly','variable':v,'series':'BASE','bin':m,'mean':float(b.get(m,np.nan)),'units':UNITS[v]})
                phase.append({'kind':'monthly','variable':v,'series':'hybrid','bin':m,'mean':float(h.get(m,np.nan)),'units':UNITS[v]})
        # Source fractions, longest fills and audit range/unit checks.
        monthly=[]; runs=[]; ranges=[]
        for v in VARS:
            s=pd.Series(src[v],index=times)
            for (y,m),g in s.groupby([s.index.year,s.index.month]): monthly.append({'variable':v,'year':y,'month':m,'hours':len(g),'BASE_hours':int((g==0).sum()),'GSWP3_hours':int((g==1).sum()),'GSWP3_fraction':float(g.mean())})
            total,start,end=longest(s.to_numpy()==1)
            runs.append({'variable':v,'longest_GSWP3_run_hours':total,'start_UTC':str(times[start]) if start is not None else '', 'end_UTC':str(times[end]) if end is not None else ''})
            vals=audit[v]; ranges.append({'variable':v,'units':UNITS[v],'min':float(vals.min()),'max':float(vals.max()),'finite':bool(np.isfinite(vals).all()),'source_flag_valid':bool(np.isin(src[v],[0,1]).all())})
        pd.DataFrame(quant).to_csv(HERE/'packed_quantization.csv',index=False)
        pd.DataFrame(monthly).to_csv(HERE/'monthly_source_fraction.csv',index=False)
        pd.DataFrame(runs).to_csv(HERE/'longest_fill_runs.csv',index=False)
        pd.DataFrame(phase).to_csv(HERE/'phase_profiles.csv',index=False)
        pd.DataFrame(ranges).to_csv(HERE/'ranges.csv',index=False)
        # A compact error plot shows actual packed-minus-audit residuals and
        # the allowed half-scale threshold for each variable.
        fig,axs=plt.subplots(len(VARS),1,figsize=(11,10))
        for ax,v,row in zip(axs,VARS,quant):
            x=np.arange(len(times)); err=packed[v]-audit[v]
            ax.plot(x,err,lw=.35,color='#225ea8'); ax.axhline(row['half_scale_factor'],color='#e6550d',lw=.7); ax.axhline(-row['half_scale_factor'],color='#e6550d',lw=.7)
            ax.set_ylabel(f"{v}\n{UNITS[v]}"); ax.grid(alpha=.2)
        axs[0].set_title('Packed minus audit residual; orange = ± half scale factor')
        axs[-1].set_xlabel('Hourly record index'); fig.tight_layout(); fig.savefig(HERE/'quantization_errors.png',dpi=160); plt.close(fig)
        # Rain conservation: BASE hourly sums from independent half-hour reads,
        # plus GSWP-filled hourly rates, each integrated as kg m-2 = mm.
        precip={'independent_base_precip_mm':float(base.PRECTmms.sum(skipna=True)*3600),'hybrid_total_mm':float(audit['PRECTmms'].sum()*3600),'hybrid_BASE_hours_mm':float(np.where(src['PRECTmms']==0,audit['PRECTmms'],0).sum()*3600),'hybrid_GSWP3_fill_mm':float(np.where(src['PRECTmms']==1,audit['PRECTmms'],0).sum()*3600),'nonnegative':bool(np.min(audit['PRECTmms'])>=0)}
        precip['BASE_component_matches_reconstruction']=abs(precip['hybrid_BASE_hours_mm']-precip['independent_base_precip_mm'])<1e-7
        # Time series daily plot with source-colored underlying values.
        colors={0:'#225ea8',1:'#e6550d'}
        fig,axs=plt.subplots(len(VARS),1,figsize=(16,15),sharex=True)
        for ax,v in zip(axs,VARS):
            s=pd.Series(audit[v],index=times); daily=s.resample('D').mean(); flag=pd.Series(src[v],index=times).resample('D').mean()
            ax.scatter(daily.index, daily, c=[colors[1 if z>=.5 else 0] for z in flag],s=2,rasterized=True)
            ax.set_ylabel(f'{v}\n{UNITS[v]}'); ax.grid(alpha=.2)
        axs[0].set_title('US-Ivo hybrid forcing daily means; orange = GSWP3-filled majority, blue = BASE majority')
        axs[-1].set_xlim(times[0],times[-1]); fig.tight_layout(); fig.savefig(HERE/'full_period_daily.png',dpi=160); plt.close(fig)
        # Requested outage windows, hourly detail to expose filled spans and joins.
        windows=[('2004 Jul-Aug','2004-07-01','2004-09-01'),('2006 Aug','2006-08-01','2006-09-01')]
        fig,axs=plt.subplots(len(windows),len(VARS),figsize=(20,8),sharex='col')
        for ri,(name,lo,hi) in enumerate(windows):
            mask=(times>=lo)&(times<hi)
            for ci,v in enumerate(VARS):
                ax=axs[ri,ci]; ax.plot(times[mask],audit[v][mask],lw=.6,color='#555')
                fill=mask&(src[v]==1); ax.scatter(times[fill],audit[v][fill],s=3,color='#e6550d')
                ax.set_title(v if ri==0 else '',fontsize=9); ax.grid(alpha=.2)
                if ci==0: ax.set_ylabel(name)
                ax.tick_params(axis='x',labelrotation=45,labelsize=7)
        fig.suptitle('Hourly forcing and GSWP3-filled samples (orange) in major BASE outage windows'); fig.tight_layout(); fig.savefig(HERE/'outage_windows.png',dpi=170); plt.close(fig)
        # monthly fill heatmap.
        mat=np.array([[next(x['GSWP3_fraction'] for x in monthly if x['variable']==v and x['year']==y and x['month']==m) for m in range(1,13)] for v in VARS for y in [2004,2005,2006]])
        labels=[f'{v} {y}' for v in VARS for y in [2004,2005,2006]]
        fig,ax=plt.subplots(figsize=(12,8)); im=ax.imshow(mat,aspect='auto',vmin=0,vmax=1,cmap='YlOrRd'); ax.set_yticks(range(len(labels)),labels); ax.set_xticks(range(12),['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec']); ax.set_title('Monthly GSWP3 fill fraction'); fig.colorbar(im,ax=ax,label='filled fraction'); fig.tight_layout(); fig.savefig(HERE/'monthly_fill_heatmap.png',dpi=170); plt.close(fig)
        # Diurnal and seasonal independent BASE/hybrid comparisons.
        fig,axs=plt.subplots(2,2,figsize=(12,8))
        for row,v in enumerate(['FSDS','TBOT']):
            for sname,sdata,style in [('BASE',base[v],'-o'),('GSWP3 bias-corrected',gs[v],':^'),('hybrid',pd.Series(audit[v],index=times),'--s')]:
                axs[row,0].plot(range(24),sdata.groupby(sdata.index.hour).mean().values,style,label=sname,ms=3)
                axs[row,1].plot(range(1,13),sdata.groupby(sdata.index.month).mean().values,style,label=sname,ms=3)
            axs[row,0].set_title(f'{v}: diurnal, UTC hour'); axs[row,1].set_title(f'{v}: monthly mean');
            for ax in axs[row]: ax.set_ylabel(UNITS[v]); ax.grid(alpha=.25); ax.legend()
        fig.tight_layout(); fig.savefig(HERE/'phase_checks.png',dpi=170); plt.close(fig)
    result={'coordinates_time':coords,'packed_checks_pass':bool(all(checks)),'packed_checks':quant,'ranges':ranges,'precipitation':precip,'source_runs':runs,'interpretation':'BASE observations are retained when valid; GSWP3 fills flagged hours. Radiation and temperature phase profiles use UTC timestamps. ZBOT is 10 m fallback and remains unverified.'}
    (HERE/'qa_results.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=2))

if __name__=='__main__': main()
