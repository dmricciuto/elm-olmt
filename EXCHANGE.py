import xarray as xr
import pandas as pd
import numpy as np
import glob
from datetime import datetime
import matplotlib.pyplot as plt

file_paths = glob.glob('/home/to0/output/EXCHANGE_run/20261201_K004U_ICB20TRCNPRDCTCBC_K004U/run/20261201_K004U_ICB20TRCNPRDCTCBC_K004U.elm.h1.2022*')
print(file_paths)
timeseries = xr.open_mfdataset(file_paths)

C_TOT = timeseries['SOIL1C_vr'] + timeseries['SOIL2C_vr'] + timeseries['SOIL3C_vr'] + timeseries['SOIL4C_vr']
N_TOT = timeseries['SOIL1N_vr'] + timeseries['SOIL2N_vr'] + timeseries['SOIL3N_vr'] + timeseries['SOIL4N_vr']
bd = timeseries['soil_bulkdensity']
FROOTC = timeseries['FROOTC']
FROOTN = timeseries['FROOTN']
FROOTC_LOSS = timeseries['FROOTC_LOSS']*3600
LITFALL = timeseries['LITFALL']*3600
DEADCROOTC = timeseries['DEADCROOTC']
DEADCROOTN = timeseries['DEADCROOTN']
LIVECROOTC = timeseries['LIVECROOTC']
LIVECROOTN = timeseries['LIVECROOTN']
root_resp = timeseries['RR']*3600
soil_resp = timeseries['SR']*3600
BGNPP = timeseries['BGNPP']*3600
NPP = timeseries['NPP']*3600
AGNPP = timeseries['AGNPP']*3600
vsw = timeseries['H2OSOI']
#SOIL1N = timeseries['SOIL1N']
print(C_TOT)
print(N_TOT)
print(bd)
print(FROOTC)
print(FROOTN)
print(FROOTC_LOSS)
print(LITFALL)
print(DEADCROOTC)
print(DEADCROOTN)
print(LIVECROOTC)
print(LIVECROOTN)
print(root_resp)
print(soil_resp)
print(BGNPP)
print(NPP)
print(vsw)

C_TOT_array = C_TOT[:,1:2,:]
N_TOT_array = N_TOT[:,1:2,:]
bd_array = bd[:,1:2,:]
vsw_array = vsw[:,1:2,:]
print(bd_array)

average_C_TOT = C_TOT_array.resample(time='ME').mean()
average_N_TOT = N_TOT_array.resample(time='ME').mean()
average_bd = bd_array.resample(time='ME').mean()
average_FROOTC = FROOTC.resample(time='ME').mean()
average_FROOTN = FROOTN.resample(time='ME').mean()
average_FROOTC_LOSS = FROOTC_LOSS.resample(time='ME').sum()
average_LITFALL = LITFALL.resample(time='ME').sum()
average_DEADCROOTC = DEADCROOTC.resample(time='ME').mean()
average_DEADCROOTN = DEADCROOTN.resample(time='ME').mean()
average_LIVECROOTC = LIVECROOTC.resample(time='ME').mean()
average_LIVECROOTN = LIVECROOTN.resample(time='ME').mean()
average_root_resp = root_resp.resample(time='ME').sum()
average_soil_resp = soil_resp.resample(time='ME').sum()
average_BGNPP = BGNPP.resample(time='ME').sum()
average_NPP = NPP.resample(time='ME').sum()
average_AGNPP = AGNPP.resample(time='ME').sum()
average_vsw = vsw_array.resample(time='ME').mean()
#average_SOIL1N = vsw_array.resample(time='ME').mean()
print(average_C_TOT)

df1 = average_C_TOT.to_dataframe(name="C_TOT")
df2 = average_N_TOT.to_dataframe(name="N_TOT") 
df3 = average_bd.to_dataframe(name="bd")
df4 = average_FROOTC.to_dataframe(name="FROOTC")
df5 = average_FROOTN.to_dataframe(name="FROOTN") 
df6 = average_FROOTC_LOSS.to_dataframe(name="FROOTC_LOSS") 
df7 = average_LITFALL.to_dataframe(name="LITFALL")
df8 = average_DEADCROOTC.to_dataframe(name="DEADCROOTC") 
df9 = average_DEADCROOTN.to_dataframe(name="DEADCROOTN") 
df10 = average_LIVECROOTC.to_dataframe(name="LIVECROOTC") 
df11 = average_LIVECROOTN.to_dataframe(name="LIVECROOTN") 
df12 = average_root_resp.to_dataframe(name="root_resp") 
df13 = average_soil_resp.to_dataframe(name="soil_resp") 
df14 = average_BGNPP.to_dataframe(name="BGNPP")
df15 = average_NPP.to_dataframe(name="NPP")
df16 = average_vsw.to_dataframe(name="vsw")
df17 = average_AGNPP.to_dataframe(name="AGNPP")
#df18 = average_SOIL1N.to_dataframe(name="SOIL1N")

df = df1.merge(df2, on='time').merge(df3, on='time').merge(df16, on='time').merge(df8, on='time').merge(df9, on='time').merge(df4, on='time').merge(df5, on='time').merge(df6, on='time').merge(df7, on='time').merge(df10, on='time').merge(df11, on='time').merge(df12, on='time').merge(df13, on='time').merge(df14, on='time').merge(df15, on='time').merge(df17, on='time')
df.index = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December']
sites = ['K004U', 'K004U','K004U','K004U','K004U','K004U','K004U','K004U','K004U','K004U','K004U','K004U']
df.insert(0, 'site', sites)
df.plot(subplots=True, layout=(3,6))
plt.savefig('K004U.png')
plt.show()
df.to_csv('K004U.csv', index=True)
