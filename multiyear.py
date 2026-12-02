import xarray as xr
import pandas as pd
import numpy as np
import glob
from datetime import datetime
import matplotlib.pyplot as plt

file_paths = glob.glob('/home/to0/output/EXCHANGE_run/20261130_K004W_ICB20TRCNPRDCTCBC_K004W/run/20261130_K004W_ICB20TRCNPRDCTCBC_K004W.elm.h0.20*')
print(file_paths)
timeseries = xr.open_mfdataset(file_paths)

#C_TOT = timeseries['SOIL1C_vr'] + timeseries['SOIL2C_vr'] + timeseries['SOIL3C_vr'] + timeseries['SOIL4C_vr']
#N_TOT = timeseries['SOIL1N_vr'] + timeseries['SOIL2N_vr'] + timeseries['SOIL3N_vr'] + timeseries['SOIL4N_vr']
#bd2 = timeseries['soil_bulkdensity']
FROOTC = timeseries['FROOTC']
ELEV = timeseries['marsh_elev']
TIDE = timeseries['H2OSFC_TIDE']/1000
SALINITY = timeseries['SALINITY']
TIME = timeseries['time']
#DEADCROOTC = timeseries['DEADCROOTC']
#DEADCROOTN = timeseries['DEADCROOTN']
#LIVECROOTC = timeseries['LIVECROOTC']
#LIVECROOTN = timeseries['LIVECROOTN']
#root_resp = timeseries['RR']*3600
#soil_resp = timeseries['SR']*3600
BGNPP = timeseries['BGNPP']*3600
NPP = timeseries['NPP']*3600
AGNPP = timeseries['AGNPP']*3600
#vsw = timeseries['H2OSOI']
#SOIL1N = timeseries['SOIL1N']
#print(C_TOT)
#print(bd2)
print(FROOTC)
#print(FROOTN)
#print(FROOTC_LOSS)
#print(LITFALL)
#print(DEADCROOTC)
#print(DEADCROOTN)
#print(LIVECROOTC)
#print(LIVECROOTN)
#print(root_resp)
#print(soil_resp)
#print(BGNPP)
#print(NPP)
#print(vsw)

#C_TOT_array = C_TOT[:,1:2,:]
#N_TOT_array = N_TOT[:,1:2,:]
#bd2_array = bd2[:,1:2,:]
#vsw_array = vsw[:,1:2,:]
#print(bd2_array)

#average_C_TOT = C_TOT_array.resample(time='ME').mean()
#average_N_TOT = N_TOT_array.resample(time='ME').mean()
#average_bd2 = bd2_array.resample(time='ME').mean()
#average_FROOTC = FROOTC.resample(time='ME').mean()
#average_FROOTN = FROOTN.resample(time='ME').mean()
#average_FROOTC_LOSS = FROOTC_LOSS.resample(time='ME').sum()
#average_LITFALL = LITFALL.resample(time='ME').sum()
#average_DEADCROOTC = DEADCROOTC.resample(time='ME').mean()
#average_DEADCROOTN = DEADCROOTN.resample(time='ME').mean()
#average_LIVECROOTC = LIVECROOTC.resample(time='ME').mean()
#average_LIVECROOTN = LIVECROOTN.resample(time='ME').mean()
#average_root_resp = root_resp.resample(time='ME').sum()
#average_soil_resp = soil_resp.resample(time='ME').sum()
#average_BGNPP = BGNPP.resample(time='ME').sum()
#average_NPP = NPP.resample(time='ME').sum()
#average_AGNPP = AGNPP.resample(time='ME').sum()
#average_vsw = vsw_array.resample(time='ME').mean()
#average_SOIL1N = vsw_array.resample(time='ME').mean()
#print(average_C_TOT)

#df1 = average_C_TOT.to_dataframe(name="C_TOT")
#df2 = average_N_TOT.to_dataframe(name="N_TOT") 
#df3 = average_bd2.to_dataframe(name="bd2")
df1 = FROOTC.to_dataframe(name="FROOTC")
df2 = ELEV.to_dataframe(name="elevation") 
#df6 = average_FROOTC_LOSS.to_dataframe(name="FROOTC_LOSS") 
df7 = SALINITY.to_dataframe(name="SALINITY")
#df8 = average_DEADCROOTC.to_dataframe(name="DEADCROOTC") 
#df9 = average_DEADCROOTN.to_dataframe(name="DEADCROOTN") 
#df10 = average_LIVECROOTC.to_dataframe(name="LIVECROOTC") 
#df11 = average_LIVECROOTN.to_dataframe(name="LIVECROOTN") 
#df12 = average_root_resp.to_dataframe(name="root_resp") 
#df13 = average_soil_resp.to_dataframe(name="soil_resp") 
df3 = BGNPP.to_dataframe(name="BGNPP")
df4 = NPP.to_dataframe(name="NPP")
#df16 = average_vsw.to_dataframe(name="vsw")
df5 = AGNPP.to_dataframe(name="AGNPP")
df6 = TIDE.to_dataframe(name="tide")

df = df1.merge(df2, on='time').merge(df3, on='time').merge(df4, on='time').merge(df6, on='time').merge(df7, on='time')#.merge(df8, on='time').merge(df9, on='time').merge(df10, on='time').merge(df11, on='time').merge(df12, on='time').merge(df13, on='time').merge(df14, on='time').merge(df15, on='time').merge(df16, on='time').merge(df17, on='time').merge(df18, on='time').merge(df3, on='time')
#df.index = ['2000', '2001', '2002', '2003', '2004', '2005', '2006', '2007', '2008', '2009', '2010', '2011', '2012', '2013', '2014', '2015']
#sites = ['K018T', 'K018T','K018T','K018T','K018T','K018T','K018T','K018T','K018T','K018T','K018T','K018T']
#df.insert(0, 'site', sites)
df.plot(subplots=True, layout=(2,3))
#df.plot()
plt.savefig('K004W.png')
plt.show()
df.to_csv('K004W.csv', index=True)
