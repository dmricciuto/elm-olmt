from netCDF4 import Dataset
import xarray as xr
import re,os,glob
import numpy as np
import matplotlib.pyplot as plt

def plot_observations(ax, case, var, model_units, label='Observations', color='tab:orange'):
    """Overlay configured observations at their calendar times, if comparable."""
    observations = getattr(case, 'obs', {})
    if var not in observations:
        return False
    values = np.asarray(observations[var], dtype=float).copy()
    if values.ndim != 1 or values.size == 0:
        return False
    valid = np.isfinite(values) & (values > -9999)
    frequency = getattr(case, 'obs_frequency', getattr(case, 'postproc_freq', '')).lower()
    first_year = getattr(case, 'obs_startyear', None)
    last_year = getattr(case, 'obs_endyear', None)
    if first_year is None or last_year is None:
        # Older case pickles can only be placed safely when the two periods match.
        first_year = getattr(case, 'postproc_startyear', None)
        last_year = getattr(case, 'postproc_endyear', None)
        expected = (last_year - first_year + 1) * {'annual': 1, 'monthly': 12}.get(frequency, 0) \
            if first_year is not None and last_year is not None else 0
        if values.size != expected:
            print('Skipping '+var+' observations: observation years are missing from case metadata')
            return False
    if frequency == 'annual':
        steps_per_year = 1
    elif frequency == 'monthly':
        steps_per_year = 12
    elif frequency == 'daily':
        steps_per_year = 365 / max(1, int(getattr(case, 'postproc_timeaverage', 1)))
    else:
        print('Skipping '+var+' observations: unsupported frequency '+frequency)
        return False
    expected = (int(last_year) - int(first_year) + 1) * steps_per_year
    if abs(values.size - expected) > max(1, steps_per_year / 2):
        print('Skipping '+var+' observations: length does not match observation years')
        return False

    errors = np.asarray(getattr(case, 'obs_err', {}).get(var, []), dtype=float)
    source_units = getattr(case, 'obs_units', {}).get(var, '')
    model_unit = str(model_units).lower().replace(' ', '')
    source_unit = str(source_units).lower().replace(' ', '')
    if source_unit in ('gcm-2d-1', 'gc/m^2/day') and 'umol' in model_unit and var == 'FPSN':
        factor = 1.0e6 / (12.0107 * 86400.0)
        values *= factor
        if errors.size == values.size:
            errors = errors * factor
    elif source_unit in ('degc', 'c', '°c') and model_unit in ('k', 'kelvin'):
        values += 273.15
    elif source_unit == 'kpa' and model_unit == 'pa':
        values *= 1000.0
        if errors.size == values.size:
            errors = errors * 1000.0

    years = int(first_year) + np.arange(values.size) / steps_per_year
    valid &= (years >= case.postproc_startyear) & (years < case.postproc_endyear + 1)
    if not np.any(valid):
        return False
    shown = np.where(valid, values, np.nan)
    ax.plot(years, shown, color=color, marker='o', markersize=2.5,
            linewidth=1, label=label)
    if errors.size == values.size:
        valid_error = valid & np.isfinite(errors) & (errors > 0)
        low = np.where(valid_error, values - errors, np.nan)
        high = np.where(valid_error, values + errors, np.nan)
        ax.fill_between(years, low, high, color=color, alpha=0.2,
                        linewidth=0)
    return True

def get_postproc_basevar(var):
    return var.split('_pft')[0].split('_col')[0]

def is_pft_var(var):
    return '_pft' in var

def is_col_var(var):
    return '_col' in var

def is_pft_group_var(var):
    return '_pftgroup_' in var

PFT_GROUP_TYPES = {
    'tree': [3, 5, 6, 9],
    'shrub': [14],
    'woody': [3, 5, 6, 9, 14],
    'moss': [18],
    'sedge': [19],
}

def do_dailytomonthly(values):
    dayspermonth=[31,28,31,30,31,30,31,31,30,31,30,31]
    npoints = len(values)
    nmonths = int(npoints/365*12)
    values = np.ma.asarray(values)
    values_out = np.ma.zeros((nmonths,) + values.shape[1:], dtype=float)
    index=0
    for m in range(0,nmonths):
        mind = m % 12
        values_out[m] = np.ma.mean(values[index:index+dayspermonth[mind]], axis=0)
        index = index+dayspermonth[mind]
    return values_out

def do_monthlytoannual(values):
    dayspermonth=[31,28,31,30,31,30,31,31,30,31,30,31]
    npoints = len(values)
    nyears = int(npoints/12)
    values = np.ma.asarray(values)
    values_out = np.ma.zeros((nyears,) + values.shape[1:], dtype=float)
    weights = np.asarray(dayspermonth, dtype=float).reshape(
            (12,) + (1,) * (values.ndim - 1))
    for y in range(0,nyears):
        values_out[y] = np.ma.sum(values[y*12:(y+1)*12]*weights, axis=0)/365
    return values_out

def do_timeaverage(values, nav):
   values = np.ma.asarray(values)
   npoints = len(values)
   values_out = np.ma.zeros((int(npoints/nav),) + values.shape[1:], dtype=float)
   for t in range(0,int(npoints/nav)):
       values_out[t] = np.ma.mean(values[t*nav:(t+1)*nav], axis=0)
   return values_out

def read_postprocess_values(file_list, basevar, var, index=0, gindex=0, xindex=0, yindex=0):
    """Read and concatenate the requested output slice without shelling out to NCO."""
    values = []
    units = ''
    for fname in file_list:
        with Dataset(fname, 'r') as ds:
            if basevar not in ds.variables:
                raise KeyError('Variable '+basevar+' not found in '+fname)
            ncvar = ds.variables[basevar]
            if units == '':
                units = getattr(ncvar, 'units', '')
            data = _slice_postprocess_array(
                    np.ma.asarray(ncvar[:]), var, index=index, gindex=gindex,
                    xindex=xindex, yindex=yindex, dimensions=ncvar.dimensions)
            values.append(np.ma.asarray(data))
    if len(values) == 0:
        return np.ma.array([]), units
    return np.ma.concatenate(values), units

def _postprocess_rundir(self, ens_num=0):
    if (ens_num > 0):
        gst = str(100000+ens_num)[1:]
        return self.rundir_UQ+'/g'+gst
    return self.rundir

def _read_hist_info(rundir, hnum):
    hist_mfilt = None
    hist_nhtfrq = None
    with open(os.path.join(rundir, 'lnd_in')) as lnd_in:
        for s in lnd_in:
            name, separator, values = s.partition('=')
            if not separator or name.strip() not in ('hist_mfilt', 'hist_nhtfrq'):
                continue
            entries = values.split(',')
            if hnum >= len(entries):
                raise ValueError('History tape h'+str(hnum)+' is not configured in '+
                                 os.path.join(rundir, 'lnd_in'))
            if name.strip() == 'hist_mfilt':
                hist_mfilt = int(entries[hnum].strip())
            else:
                hist_nhtfrq = int(entries[hnum].strip())
    if hist_nhtfrq is None:
        raise ValueError('hist_nhtfrq not found in '+os.path.join(rundir, 'lnd_in'))
    if (hist_nhtfrq == 0):
        nperyear=12
    else:
        nperyear = max(abs(8760/hist_nhtfrq), 1)
    return hist_mfilt, hist_nhtfrq, nperyear

def _infer_hist_info_from_files(file_list_all):
    if len(file_list_all) == 0:
        return None, 0, 12
    with Dataset(file_list_all[0], 'r') as ds:
        if 'time' not in ds.dimensions:
            return None, 0, 12
        nperyear = max(len(ds.dimensions['time']), 1)
    if (nperyear == 12):
        hist_nhtfrq = 0
    else:
        hist_nhtfrq = -int(round(8760.0/nperyear))
    return nperyear, hist_nhtfrq, nperyear

def _history_file_year(fname, hist_nhtfrq):
    match = re.search(r'\.(\d{4})(?:-|$)', os.path.basename(fname))
    if match:
        return int(match.group(1))
    if (hist_nhtfrq == 0):
        return int(fname.split('-')[-2][-4:])
    return int(fname.split('-')[-4][-4:])

def _postprocess_file_list(self, rundir, hnum, startyear=-1, endyear=9999):
    pattern = os.path.join(rundir, self.casename+'.elm.h'+str(hnum)+'.*.nc')
    file_list_all = np.sort(glob.glob(pattern))
    if len(file_list_all) == 0:
        return [], startyear, endyear, 0, 12
    try:
        hist_mfilt, hist_nhtfrq, nperyear = _read_hist_info(rundir, hnum)
    except ValueError:
        hist_mfilt, hist_nhtfrq, nperyear = _infer_hist_info_from_files(file_list_all)
    file_list = []
    firstyear = startyear
    lastyr = None
    for f in file_list_all:
        yr = _history_file_year(f, hist_nhtfrq)
        if (firstyear < 0):
            firstyear = yr
        if (endyear >= 9999):
            lastyr = yr
        if (yr >= firstyear and yr <= endyear):
            file_list.append(f)
    if (endyear >= 9999 and lastyr is not None):
        endyear=lastyr
        if (nperyear != 12):
            # If not monthly files, ignore the last file; it only represents one timestep.
            file_list = file_list[:-1]
    return file_list, firstyear, endyear, hist_nhtfrq, nperyear

def _indexed_dimension(var):
    if is_pft_var(var):
        return 'pft'
    if is_col_var(var):
        return 'column'
    return None

def _available_history_streams(self, rundir):
    pattern = os.path.join(rundir, self.casename+'.elm.h*.nc')
    streams = set()
    for fname in glob.glob(pattern):
        match = re.search(r'\.elm\.h(\d+)\.', os.path.basename(fname))
        if match:
            streams.add(int(match.group(1)))
    return sorted(streams)

def _postprocess_file_list_for_variable(self, rundir, basevar, var, preferred_hnum,
        startyear=-1, endyear=9999):
    """Choose the highest-resolution stream with the requested indexed dimension."""
    expected_dimension = _indexed_dimension(var)
    candidates = []
    available_streams = _available_history_streams(self, rundir)
    stream_numbers = (
        ([preferred_hnum] if preferred_hnum in available_streams else []) +
        [value for value in available_streams if value != preferred_hnum]
    )
    for hnum in stream_numbers:
        file_list, firstyear, selected_endyear, hist_nhtfrq, nperyear = \
                _postprocess_file_list(
                        self, rundir, hnum, startyear=startyear, endyear=endyear)
        if len(file_list) == 0:
            continue
        with Dataset(file_list[0], 'r') as ds:
            if basevar not in ds.variables:
                continue
            dimensions = ds.variables[basevar].dimensions
            if expected_dimension is not None and expected_dimension not in dimensions:
                continue
        record_count = 0
        for fname in file_list:
            with Dataset(fname, 'r') as ds:
                if basevar not in ds.variables:
                    record_count = -1
                    break
                record_count += len(ds.dimensions.get('time', []))
        if record_count < 0:
            continue
        candidates.append((
            record_count, hnum == preferred_hnum, hnum, file_list, firstyear,
            selected_endyear, hist_nhtfrq, nperyear,
        ))
    if len(candidates) == 0:
        return [], startyear, endyear, 0, 12, preferred_hnum
    _, _, hnum, file_list, firstyear, selected_endyear, hist_nhtfrq, nperyear = \
            max(candidates, key=lambda item: (item[0], item[1]))
    return file_list, firstyear, selected_endyear, hist_nhtfrq, nperyear, hnum

def _postprocess_requests(self):
    requests = []
    for v in self.postproc_vars:
        hnum=1
        dailytomonthly=False
        annualmean=False
        if (self.postproc_freq == 'annual'):
            hnum=0
            annualmean=True
        elif (self.postproc_freq == 'monthly'):
            dailytomonthly=True
        elif (self.postproc_freq == 'daily' or self.postproc_freq == 'hourly'):
            pass
        else:
            continue
        mypfts=[0]
        if (is_pft_group_var(v)):
            hnum=2
            mypfts=[0]
        elif (is_pft_var(v)):
            hnum=2
            mypfts=self.postproc_pfts
        elif (is_col_var(v)):
            hnum=2
            mypfts=self.postproc_cols
        aggregate_topounit = (
            _case_is_peatlands(self) and
            not is_pft_var(v) and
            not is_col_var(v) and
            get_postproc_basevar(v) in ['NPP', 'HR']
        )
        if aggregate_topounit:
            # These calibration targets must exclude the unmeasured boardwalk
            # topounit, so read their native PFT/column values from h2.
            hnum=2
        aggregate_pft_group = _case_is_peatlands(self) and is_pft_group_var(v)
        for p in mypfts:
            var_out = v
            if ((is_pft_var(v) and not is_pft_group_var(v)) or is_col_var(v)):
                var_out = var_out+str(p)
            requests.append({
                'var': v,
                'basevar': get_postproc_basevar(v),
                'var_out': var_out,
                'index': p,
                'hnum': hnum,
                'dailytomonthly': dailytomonthly,
                'annualmean': annualmean,
                'aggregate_topounit': aggregate_topounit,
                'aggregate_pft_group': aggregate_pft_group,
            })
    return requests

def _slice_postprocess_array(data, var, index=0, gindex=0, xindex=0, yindex=0,
        dimensions=None):
    if dimensions is not None:
        dimensions = tuple(dimensions)
        indexed_dimension = _indexed_dimension(var)
        if indexed_dimension is not None:
            if indexed_dimension not in dimensions:
                raise ValueError(
                    'Requested '+indexed_dimension+' index for '+var+
                    ', but history dimensions are '+str(dimensions))
            return np.ma.take(data, index, axis=dimensions.index(indexed_dimension))
    if (data.ndim == 4):
        return data[:, index, yindex, xindex]
    if (data.ndim == 3):
        return data[:, index, gindex]
    values = data[:, gindex]
    if (is_pft_var(var) or is_col_var(var)):
        values = data[:, index]
    return values

def _postprocess_factor(units, annualmean=False):
    factor = 1.0
    if (units == 'gC/m^2/s' or units == 'gN/m^2/s' or units == 'gP/m^2/s'):
        nutrient = units[1]
        if annualmean:
            units = 'g'+nutrient+'/m^2/yr'
            factor = 24*3600*365.
        else:
            units = 'g'+nutrient+'/m^2/day'
            factor = 24*3600
    if (units == 'mm/s'):
        if annualmean:
            units = 'mm/yr'
            factor = 24*3600*365.
        else:
            units = 'mm/day'
            factor = 24*3600
    return factor, units

def _case_is_peatlands(self):
    sitegroup = str(getattr(self, 'sitegroup', '')).strip().strip("'\"")
    return sitegroup.lower() in ('peatlands', 'fluxnet_shuttle_peatlands') or bool(getattr(self, 'humhol', False))

def _requested_peatlands_topounit(self):
    topounit_value = str(getattr(self, 'postproc_topounit', -1)).strip().strip("'\"")
    topounit = int(topounit_value)
    if topounit < 0 and hasattr(self, 'siteinfo'):
        topounit = int(str(self.siteinfo.get('topounit', -1)).strip().strip("'\""))
    if topounit < 0:
        topounit = 1
    return topounit

def _history_topounits_for_request(topounit):
    # Peatlands topoindices are zero-based in Peatlands_pftdata.txt/configs,
    # while ELM's pfts1d_topounit history coordinate is one-based.
    # Peatlands topoindex 1 represents the bog aggregate: hollow+hummock.
    if int(topounit) == 1:
        return [2, 3]
    return [int(topounit) + 1]

def _available_peatlands_history_topounits(pft_topounit=None, pft_active=None, pft_weight=None,
        col_topounit=None, col_active=None, col_weight=None):
    available = []

    def add_topounits(topounit_values, active_values, weight_values):
        if topounit_values is None:
            return
        topounit_values = np.asarray(topounit_values, dtype=int)
        mask = np.ones(topounit_values.shape, dtype=bool)
        if active_values is not None:
            mask = mask & (np.asarray(active_values, dtype=int) > 0)
        if weight_values is not None:
            mask = mask & (np.asarray(weight_values, dtype=float) > 0.0)
        for value in topounit_values[mask]:
            value = int(value)
            if value > 0 and value not in available:
                available.append(value)

    add_topounits(pft_topounit, pft_active, pft_weight)
    add_topounits(col_topounit, col_active, col_weight)
    return available

def _resolve_peatlands_topounit_request(topounit, pft_topounit=None, pft_active=None,
        pft_weight=None, col_topounit=None, col_active=None, col_weight=None):
    available = _available_peatlands_history_topounits(
            pft_topounit=pft_topounit, pft_active=pft_active, pft_weight=pft_weight,
            col_topounit=col_topounit, col_active=col_active, col_weight=col_weight)
    if len(available) == 1:
        return 0, available
    return topounit, _history_topounits_for_request(topounit)

def _unique_preserve_order(values):
    out = []
    for value in values:
        if value not in out:
            out.append(value)
    return out

def _aggregate_history_pfts(data, pft_topounit, pft_type, pft_weight, pft_active,
        requested_topounits, npfts=22):
    values_out = np.ma.masked_all((data.shape[0], npfts), dtype=float)
    pft_topounit = np.asarray(pft_topounit, dtype=int)
    pft_type = np.asarray(pft_type, dtype=int)
    pft_weight = np.asarray(pft_weight, dtype=float)
    pft_active = np.asarray(pft_active, dtype=int)
    requested_topounits = np.asarray(requested_topounits, dtype=int)
    for pft in range(npfts):
        mask = (
            np.isin(pft_topounit, requested_topounits) &
            (pft_type == pft) &
            (pft_active > 0) &
            (pft_weight > 0.0)
        )
        if not np.any(mask):
            continue
        weights = pft_weight[mask]
        values_out[:, pft] = np.ma.average(data[:, mask], axis=1, weights=weights)
    return values_out

def _aggregate_history_columns(data, col_topounit, col_weight, col_active, requested_topounits):
    col_topounit = np.asarray(col_topounit, dtype=int)
    col_weight = np.asarray(col_weight, dtype=float)
    col_active = np.asarray(col_active, dtype=int)
    requested_topounits = np.asarray(requested_topounits, dtype=int)
    mask = (
        np.isin(col_topounit, requested_topounits) &
        (col_active > 0) &
        (col_weight > 0.0)
    )
    if not np.any(mask):
        return np.ma.masked_all((data.shape[0],), dtype=float)
    return np.ma.average(data[:, mask], axis=1, weights=col_weight[mask])

def _aggregate_history_topounits(ds, data, requested_topounits, varname):
    """Area-average a native PFT or column field over selected topounits."""
    ncvar = ds.variables[varname]
    if 'pft' in ncvar.dimensions:
        dimname = 'pft'
        prefix = 'pfts1d_'
    elif 'column' in ncvar.dimensions:
        dimname = 'column'
        prefix = 'cols1d_'
    else:
        raise ValueError(
            'Topounit aggregation for '+varname+' requires a pft or column dimension; found '+
            str(ncvar.dimensions)
        )
    if len(ncvar.dimensions) != 2 or ncvar.dimensions.index(dimname) != 1:
        raise ValueError(
            'Topounit aggregation for '+varname+' expected dimensions (time,'+dimname+
            '); found '+str(ncvar.dimensions)
        )

    topounit_name = prefix+'topounit'
    if topounit_name not in ds.variables:
        raise KeyError('Variable '+topounit_name+' not found with '+varname)
    topounit = np.asarray(ds.variables[topounit_name][:], dtype=int)

    weight_name = prefix+'wtgcell'
    if weight_name not in ds.variables:
        weight_name = prefix+'wttopounit'
    if weight_name not in ds.variables:
        raise KeyError('No '+prefix+'wtgcell or '+prefix+'wttopounit weights found with '+varname)
    weight = np.asarray(ds.variables[weight_name][:], dtype=float)

    active_name = prefix+'active'
    if active_name in ds.variables:
        active = np.asarray(ds.variables[active_name][:], dtype=int)
    else:
        active = np.ones_like(topounit)
    mask = (
        np.isin(topounit, np.asarray(requested_topounits, dtype=int)) &
        (active > 0) &
        (weight > 0.0)
    )
    if not np.any(mask):
        raise ValueError(
            'No active '+dimname+' entries found for history topounits '+
            str(list(requested_topounits))+' while processing '+varname
        )
    return np.ma.average(data[:, mask], axis=1, weights=weight[mask])

def _aggregate_history_pft_group(ds, data, requested_topounits, group_name, varname):
    """Sum selected PFT contributions per unit measured topounit area."""
    ncvar = ds.variables[varname]
    if len(ncvar.dimensions) != 2 or 'pft' not in ncvar.dimensions:
        raise ValueError(
            'PFT-group aggregation for '+varname+' expected dimensions (time,pft); found '+
            str(ncvar.dimensions)
        )
    if group_name not in PFT_GROUP_TYPES:
        raise ValueError('Unknown PFT group '+group_name+' for '+varname)
    required = ['pfts1d_topounit', 'pfts1d_itype_veg']
    for name in required:
        if name not in ds.variables:
            raise KeyError('Variable '+name+' not found with '+varname)
    weight_name = 'pfts1d_wtgcell'
    if weight_name not in ds.variables:
        weight_name = 'pfts1d_wttopounit'
    if weight_name not in ds.variables:
        raise KeyError('No pfts1d_wtgcell or pfts1d_wttopounit weights found with '+varname)

    topounit = np.asarray(ds.variables['pfts1d_topounit'][:], dtype=int)
    vegetation_type = np.asarray(ds.variables['pfts1d_itype_veg'][:], dtype=int)
    weight = np.asarray(ds.variables[weight_name][:], dtype=float)
    if 'pfts1d_active' in ds.variables:
        active = np.asarray(ds.variables['pfts1d_active'][:], dtype=int)
    else:
        active = np.ones_like(topounit)
    area_mask = (
        np.isin(topounit, np.asarray(requested_topounits, dtype=int)) &
        (active > 0) &
        (weight > 0.0)
    )
    group_mask = area_mask & np.isin(
            vegetation_type, np.asarray(PFT_GROUP_TYPES[group_name], dtype=int))
    if not np.any(group_mask):
        raise ValueError(
            'No active PFTs in group '+group_name+' found for history topounits '+
            str(list(requested_topounits))+' while processing '+varname
        )
    measured_weight = np.sum(weight[area_mask])
    return np.ma.sum(data[:, group_mask] * weight[group_mask], axis=1) / measured_weight

def _finalize_postprocess_values(self, values, units, startyear, hist_nhtfrq, nperyear,
        dailytomonthly=False, annualmean=False):
    factor, units = _postprocess_factor(units, annualmean=annualmean)
    values = values*factor
    if (dailytomonthly and hist_nhtfrq == -24):
        values_out = do_dailytomonthly(values)
        nperyear_out = 12
    elif (annualmean):
        if (hist_nhtfrq == 0):
            values_out = do_monthlytoannual(values)
        else:
            if (nperyear >= 1):
                values_out = do_timeaverage(values, int(nperyear))
            else:
                values_out = values[:]
        nperyear_out = 1
    else:
        if (self.postproc_timeaverage > 1):
            values_out = do_timeaverage(values, self.postproc_timeaverage)
            nperyear_out = int(nperyear/self.postproc_timeaverage)
        else:
            values_out = values[:]
            nperyear_out = nperyear
    taxis = np.zeros([len(values_out)],float)
    for t in range(0,len(values_out)):
        taxis[t] = startyear+t/nperyear_out
    return values_out, taxis, units

def write_peatlands_pft_postprocessed_netcdf(self, filename='', startyear=-1, endyear=9999,
        gindex=0, xindex=0, yindex=0):
    """Write Peatlands indexed output as time x 22-PFT arrays."""
    if not _case_is_peatlands(self):
        return ''
    if len(getattr(self, 'postproc_vars', [])) == 0:
        return ''

    rundir = _postprocess_rundir(self, ens_num=0)
    indexed_request = next((
        value for value in self.postproc_vars
        if is_pft_var(value) or is_col_var(value)
    ), None)
    if indexed_request is None:
        return ''
    file_list, firstyear, _, hist_nhtfrq, nperyear, hnum = \
            _postprocess_file_list_for_variable(
                    self, rundir, get_postproc_basevar(indexed_request),
                    indexed_request, 2, startyear=startyear, endyear=endyear)
    if len(file_list) == 0:
        print('No indexed PFT/column output files found for Peatlands postprocessed NetCDF in '+rundir)
        return ''

    topounit = _requested_peatlands_topounit(self)
    requested_vars = _unique_preserve_order([
        get_postproc_basevar(v) for v in self.postproc_vars
    ])
    dailytomonthly = (str(getattr(self, 'postproc_freq', '')).lower() == 'monthly')
    annualmean = (str(getattr(self, 'postproc_freq', '')).lower() == 'annual')

    pft_values_by_var = {}
    col_values_by_var = {}
    units_by_var = {}
    pft_topounit = None
    pft_type = None
    pft_weight = None
    pft_weight_name = ''
    pft_active = None
    col_topounit = None
    col_weight = None
    col_weight_name = ''
    col_active = None
    skipped_vars = set()
    for fname in file_list:
        with Dataset(fname, 'r') as ds:
            if pft_topounit is None:
                if 'pfts1d_topounit' in ds.variables:
                    pft_topounit = np.asarray(ds.variables['pfts1d_topounit'][:])
                    pft_type = np.asarray(ds.variables['pfts1d_itype_veg'][:])
                    if 'pfts1d_wtgcell' in ds.variables:
                        pft_weight = np.asarray(ds.variables['pfts1d_wtgcell'][:])
                        pft_weight_name = 'pfts1d_wtgcell'
                    else:
                        pft_weight = np.asarray(ds.variables['pfts1d_wttopounit'][:])
                        pft_weight_name = 'pfts1d_wttopounit'
                    if 'pfts1d_active' in ds.variables:
                        pft_active = np.asarray(ds.variables['pfts1d_active'][:])
                    else:
                        pft_active = np.ones_like(pft_type)
            if col_topounit is None:
                if 'cols1d_topounit' in ds.variables:
                    col_topounit = np.asarray(ds.variables['cols1d_topounit'][:])
                    if 'cols1d_wtgcell' in ds.variables:
                        col_weight = np.asarray(ds.variables['cols1d_wtgcell'][:])
                        col_weight_name = 'cols1d_wtgcell'
                    else:
                        col_weight = np.asarray(ds.variables['cols1d_wttopounit'][:])
                        col_weight_name = 'cols1d_wttopounit'
                    if 'cols1d_active' in ds.variables:
                        col_active = np.asarray(ds.variables['cols1d_active'][:])
                    else:
                        col_active = np.ones_like(col_topounit)
            for var in requested_vars:
                if var not in ds.variables:
                    continue
                ncvar = ds.variables[var]
                if var not in units_by_var:
                    units_by_var[var] = getattr(ncvar, 'units', '')
                if 'pft' in ncvar.dimensions:
                    pft_axis = ncvar.dimensions.index('pft')
                    if pft_axis != 1 or len(ncvar.dimensions) != 2:
                        if var not in skipped_vars:
                            print('Skipping Peatlands PFT postprocessing for '+var+
                                    ': expected dimensions (time,pft), found '+str(ncvar.dimensions))
                            skipped_vars.add(var)
                        continue
                    pft_values_by_var.setdefault(var, []).append(np.ma.asarray(ncvar[:]))
                elif 'column' in ncvar.dimensions:
                    col_axis = ncvar.dimensions.index('column')
                    if col_axis != 1 or len(ncvar.dimensions) != 2:
                        if var not in skipped_vars:
                            print('Skipping Peatlands column postprocessing for '+var+
                                    ': expected dimensions (time,column), found '+str(ncvar.dimensions))
                            skipped_vars.add(var)
                        continue
                    col_values_by_var.setdefault(var, []).append(np.ma.asarray(ncvar[:]))
                else:
                    if var not in skipped_vars:
                        print('Skipping Peatlands PFT postprocessing for '+var+
                                ': expected pft or column dimension, found '+str(ncvar.dimensions))
                        skipped_vars.add(var)

    if len(pft_values_by_var) == 0 and len(col_values_by_var) == 0:
        print('No requested PFT or column variables found in h2 output for Peatlands postprocessed NetCDF')
        return ''

    topounit, history_topounits = _resolve_peatlands_topounit_request(
            topounit, pft_topounit=pft_topounit, pft_active=pft_active,
            pft_weight=pft_weight, col_topounit=col_topounit, col_active=col_active,
            col_weight=col_weight)

    processed_pft = {}
    processed_col = {}
    taxis = None
    units_out = {}
    for var, chunks in pft_values_by_var.items():
        raw = np.ma.concatenate(chunks, axis=0)
        pft_values = _aggregate_history_pfts(raw, pft_topounit, pft_type, pft_weight,
                pft_active, history_topounits, npfts=22)
        finalized = []
        for pft in range(22):
            values_out, taxis_var, units = _finalize_postprocess_values(
                    self, pft_values[:, pft], units_by_var.get(var, ''), firstyear,
                    hist_nhtfrq, nperyear, dailytomonthly=dailytomonthly,
                    annualmean=annualmean)
            finalized.append(values_out)
            taxis = taxis_var
            units_out[var] = units
        processed_pft[var] = np.ma.vstack(finalized).T
    for var, chunks in col_values_by_var.items():
        raw = np.ma.concatenate(chunks, axis=0)
        col_values = _aggregate_history_columns(raw, col_topounit, col_weight,
                col_active, history_topounits)
        values_out, taxis_var, units = _finalize_postprocess_values(
                self, col_values, units_by_var.get(var, ''), firstyear,
                hist_nhtfrq, nperyear, dailytomonthly=dailytomonthly,
                annualmean=annualmean)
        processed_col[var] = values_out
        taxis = taxis_var
        units_out[var] = units

    if filename == '':
        outdir = os.path.join(rundir, '..', 'diagnostics')
        os.makedirs(outdir, exist_ok=True)
        filename = os.path.join(outdir, self.casename+
                '_peatlands_topounit'+str(topounit)+'_pft_postprocessed.nc')

    with Dataset(filename, 'w') as ds_out:
        ds_out.createDimension('time', len(taxis))
        ds_out.createDimension('natpft', 22)
        time_var = ds_out.createVariable('time', 'f8', ('time',))
        time_var[:] = taxis
        time_var.long_name = 'postprocessed time axis'
        pft_var = ds_out.createVariable('natpft', 'i4', ('natpft',))
        pft_var[:] = np.arange(22)
        pft_var.long_name = 'ELM natural vegetation PFT index'
        for var, values in processed_pft.items():
            outvar = ds_out.createVariable(var, 'f8', ('time', 'natpft'),
                    fill_value=1.0e36)
            outvar[:, :] = np.ma.filled(values, 1.0e36)
            outvar.units = units_out.get(var, '')
            outvar.long_name = var+' aggregated to requested Peatlands topounit PFT classes'
        for var, values in processed_col.items():
            outvar = ds_out.createVariable(var, 'f8', ('time',), fill_value=1.0e36)
            outvar[:] = np.ma.filled(values, 1.0e36)
            outvar.units = units_out.get(var, '')
            outvar.long_name = var+' aggregated to requested Peatlands topounit columns'
        ds_out.title = 'OLMT Peatlands topounit postprocessed output'
        ds_out.case = getattr(self, 'casename', '')
        ds_out.site = getattr(self, 'site', '')
        ds_out.sitegroup = getattr(self, 'sitegroup', '')
        ds_out.requested_topounit = int(topounit)
        ds_out.requested_topounit_indexing = 'zero-based Peatlands topoindex'
        ds_out.history_topounits = ','.join([str(v) for v in history_topounits])
        ds_out.history_topounit_indexing = 'one-based ELM pfts1d_topounit'
        ds_out.postprocessing_frequency = getattr(self, 'postproc_freq', '')
        ds_out.postprocessing_variables = ','.join(requested_vars)
        ds_out.pft_weight_variable = pft_weight_name
        ds_out.column_weight_variable = col_weight_name
    print('Wrote Peatlands PFT postprocessed NetCDF output: '+filename)
    return filename

def postprocess_member(self, ens_num=0, startyear=-1, endyear=9999, gindex=0, xindex=0, yindex=0):
    """Postprocess all configured variables for one member with one pass per history stream."""
    requests = _postprocess_requests(self)
    if len(requests) == 0:
        return
    rundir = _postprocess_rundir(self, ens_num=ens_num)
    requests_by_hnum = {}
    for req in requests:
        files, _, _, _, _, selected_hnum = _postprocess_file_list_for_variable(
                self, rundir, req['basevar'], req['var'], req['hnum'],
                startyear=startyear, endyear=endyear)
        if len(files) == 0:
            raise FileNotFoundError(
                'No compatible history stream contains '+req['basevar']+
                ' for '+req['var']+' in '+rundir)
        req['hnum'] = selected_hnum
        requests_by_hnum.setdefault(req['hnum'], []).append(req)

    requested_topounits = None
    if any(req['aggregate_topounit'] or req['aggregate_pft_group'] for req in requests):
        requested_topounits = _history_topounits_for_request(
                _requested_peatlands_topounit(self))

    for hnum, h_requests in requests_by_hnum.items():
        file_list, firstyear, _, hist_nhtfrq, nperyear = _postprocess_file_list(
                self, rundir, hnum, startyear=startyear, endyear=endyear)
        if len(file_list) == 0:
            raise FileNotFoundError('No output files found for h'+str(hnum)+' in '+rundir)

        values_by_var = {}
        units_by_var = {}
        remaining_dimensions = {}
        requests_by_basevar = {}
        for req in h_requests:
            values_by_var[req['var_out']] = []
            requests_by_basevar.setdefault(req['basevar'], []).append(req)

        for fname in file_list:
            with Dataset(fname, 'r') as ds:
                for basevar, base_requests in requests_by_basevar.items():
                    if basevar not in ds.variables:
                        raise KeyError('Variable '+basevar+' not found in '+fname)
                    ncvar = ds.variables[basevar]
                    if basevar not in units_by_var:
                        units_by_var[basevar] = getattr(ncvar, 'units', '')
                    data = np.ma.asarray(ncvar[:])
                    for req in base_requests:
                        if req['aggregate_pft_group']:
                            group_name = req['var'].split('_pftgroup_', 1)[1]
                            values = _aggregate_history_pft_group(
                                    ds, data, requested_topounits, group_name, basevar)
                        elif req['aggregate_topounit']:
                            values = _aggregate_history_topounits(
                                    ds, data, requested_topounits, basevar)
                        else:
                            values = _slice_postprocess_array(
                                    data, req['var'], index=req['index'],
                                    gindex=gindex, xindex=xindex, yindex=yindex,
                                    dimensions=ncvar.dimensions)
                        if np.ndim(values) == 2:
                            indexed_dimension = _indexed_dimension(req['var'])
                            extra_dimensions = [dimension for dimension in ncvar.dimensions
                                                if dimension not in ('time', indexed_dimension)]
                            if len(extra_dimensions) != 1:
                                raise ValueError('Cannot label remaining dimensions for '+
                                                 req['var']+': '+str(ncvar.dimensions))
                            remaining_dimensions[req['var_out']] = extra_dimensions[0]
                        values_by_var[req['var_out']].append(values)

        for req in h_requests:
            values = np.ma.concatenate(values_by_var[req['var_out']])
            values_out, taxis, _ = _finalize_postprocess_values(
                    self, values, units_by_var.get(req['basevar'], ''), firstyear,
                    hist_nhtfrq, nperyear, dailytomonthly=req['dailytomonthly'],
                    annualmean=req['annualmean'])
            if values_out.ndim == 1:
                outputs = [(req['var_out'], values_out)]
            elif values_out.ndim == 2:
                dimension = remaining_dimensions[req['var_out']]
                outputs = [(req['var_out']+'_'+dimension+str(layer+1), values_out[:, layer])
                           for layer in range(values_out.shape[1])]
            else:
                raise ValueError('Unsupported postprocessed shape for '+req['var']+': '+
                                 str(values_out.shape))
            for var_out, layer_values in outputs:
                if ens_num > 0:
                    if var_out not in self.output:
                        self.output[var_out] = np.zeros([len(layer_values),self.nsamples],float)
                    self.output[var_out][:,ens_num-1] = layer_values
                else:
                    self.output[var_out] = layer_values
            self.output['taxis'] = taxis

# -- Get sorted list of .nc files --
def sorted_h0_files(directory):
    files = glob.glob(os.path.join(directory, '*.elm.h0.*-01-01-00000.nc'))
    return sorted(files, key=lambda f: int(re.search(r'\.(\d+)-01-01-00000\.nc', f).group(1)))

#Plot ad and final spinup together
def plot_spinup(self, plotvars=[]):
    if not plotvars:
        plotvars = ['NEE','TOTVEGC','TOTSOMC','GPP','NPP']
    fn_dir = self.rundir
    ad_dir = self.rundir.replace(self.casename,self.dependcase)
    print(fn_dir)
    print(ad_dir)
    #Ignore first file
    files1 = sorted_h0_files(ad_dir)[1:]
    files2 = sorted_h0_files(fn_dir)[1:]

    # -- Load datasets --
    ds1 = xr.open_mfdataset(files1, combine='nested', concat_dim='time')
    ds2 = xr.open_mfdataset(files2, combine='nested', concat_dim='time')

    # -- Extract years from filenames --
    years1 = [int(re.search(r'\.(\d+)-01-01-00000\.nc', f).group(1)) for f in files1]
    years2 = [int(re.search(r'\.(\d+)-01-01-00000\.nc', f).group(1)) for f in files2]
    years2_offset = [y + max(years1) for y in years2]  # offset second series

    # -- Assign time coordinates --
    ds1 = ds1.assign_coords(time=years1)
    ds2 = ds2.assign_coords(time=years2_offset)

    # -- Concatenate datasets --
    ds_combined = xr.concat([ds1, ds2], dim='time')

    for v in plotvars:
    # -- Extract and spatially average NEE --
        vals = ds_combined[v]
        vals_mean = vals.mean(dim=('lndgrid'))  # or 'gridcell' if applicable
        ylabel = v
        if (v == 'NEE' or v == 'GPP' or v == 'NPP'):
            #Convert to gC/m2/yr
            vals_mean=abs(vals_mean)*24*3600*365
        if (v == 'NEE'):
            #Log scale
            vals_mean = np.log10(vals_mean)
            ylabel = "log10(NEE)"

        transition_year = max(years1)

        # -- Plotting --
        plt.figure(figsize=(10, 5))
        plt.plot(ds_combined['time'], vals_mean, marker='o')
        plt.title(v+" during spinup")
        plt.xlabel("Year")
        plt.ylabel(ylabel)
        # Horizontal line at y=0
        if (v == 'NEE'):
            plt.axhline(0, color='red', linestyle='--', label='NEE threshold (1 gC/m2/yr)')

        # Vertical line at transition between dirs
        plt.axvline(transition_year, color='blue', linestyle=':', label=f'Spinup transition')

        plt.grid(True)
        os.system('mkdir -p '+self.rundir+'/../diagnostics')
        plt.savefig(self.rundir+'/../diagnostics/spinup_plot_'+v+'.png')
             
def postprocess(self, var, index=0, gindex=0, startyear=-1, endyear=9999, hnum=0, \
        dailytomonthly=False, annualmean=False,  meanseasonalcycle=False, \
        xindex=0,yindex=0, ens_num=0, plot=False):
    rundir = _postprocess_rundir(self, ens_num=ens_num)
    os.chdir(rundir)
    requested_startyear = startyear
    requested_endyear = endyear
    basevar = get_postproc_basevar(var)
    indexed_var = is_pft_var(var) or is_col_var(var)
    if indexed_var:
        file_list, firstyear, endyear, hist_nhtfrq, nperyear, hnum = \
                _postprocess_file_list_for_variable(
                        self, rundir, basevar, var, hnum,
                        startyear=startyear, endyear=endyear)
    else:
        file_list, firstyear, endyear, hist_nhtfrq, nperyear = _postprocess_file_list(
                self, rundir, hnum, startyear=startyear, endyear=endyear)
    if len(file_list) == 0 and hnum == 1 and not indexed_var:
        file_list, firstyear, endyear, hist_nhtfrq, nperyear = _postprocess_file_list(
                self, rundir, 0, startyear=requested_startyear, endyear=requested_endyear)
        if len(file_list) > 0:
            hnum = 0
    startyear = firstyear
    if len(file_list) == 0:
        raise FileNotFoundError('No output files found for variable '+var+' in '+rundir)
    try:
        values, units = read_postprocess_values(file_list, basevar, var, index=index, \
                gindex=gindex, xindex=xindex, yindex=yindex)
    except KeyError as err:
        # A variable can be placed on a different daily tape from the
        # preferred subgrid stream (for example, RAIN is grid-level on h2
        # while PFT/column diagnostics are on h3). Search every available
        # tape for the highest-resolution compatible copy before failing.
        fallback_file_list, fallback_firstyear, fallback_endyear, fallback_hist_nhtfrq, \
                fallback_nperyear, fallback_hnum = _postprocess_file_list_for_variable(
                        self, rundir, basevar, var, hnum,
                        startyear=requested_startyear, endyear=requested_endyear)
        if len(fallback_file_list) == 0 or fallback_hnum == hnum:
            raise err
        try:
            values, units = read_postprocess_values(fallback_file_list, basevar, var,
                    index=index, gindex=gindex, xindex=xindex, yindex=yindex)
        except KeyError:
            raise err
        file_list = fallback_file_list
        startyear = fallback_firstyear
        endyear = fallback_endyear
        hist_nhtfrq = fallback_hist_nhtfrq
        nperyear = fallback_nperyear
        hnum = fallback_hnum
    #change flux units
    factor = 1.0
    if (units == 'gC/m^2/s' or units == 'gN/m^2/s' or units == 'gP/m^2/s'):
        nutrient = units[1]
        if annualmean:
            units = 'g'+nutrient+'/m^2/yr'
            factor = 24*3600*365.
        else:
            units = 'g'+nutrient+'/m^2/day'
            factor = 24*3600
    if (units == 'mm/s'):
        if annualmean:
            units = 'mm/yr'
            factor = 24*3600*365.
        else:
            units = 'mm/day'
            factor = 24*3600

    values = values*factor

    if (dailytomonthly and hist_nhtfrq == -24):
      values_out = do_dailytomonthly(values)
      nperyear_out = 12
    elif (annualmean):
      if (hist_nhtfrq == 0):
          values_out = do_monthlytoannual(values)
      else:
          if (nperyear >= 1):
            values_out = do_timeaverage(values, int(nperyear))
      nperyear_out = 1
    else:
        if (self.postproc_timeaverage > 1):
            values_out = do_timeaverage(values, self.postproc_timeaverage)
            nperyear_out = int(nperyear/self.postproc_timeaverage)
        else:
            #no averaging requested
            values_out = values[:]
            nperyear_out = nperyear
    var_out = var
    if (is_pft_var(var) or is_col_var(var)):
        var_out = var_out+str(index)
    if (ens_num > 0 and not var_out in self.output):
        self.output[var_out] = np.zeros([len(values_out),self.nsamples],float)
    if (ens_num > 0):
        self.output[var_out][:,ens_num-1] = values_out
    else:
        self.output[var_out]=values_out
    if not hasattr(self, 'output_units'):
        self.output_units = {}
    self.output_units[var_out] = units
    self.output['taxis'] = np.zeros([len(values_out)],float)
    for t in range(0,len(values_out)):
        self.output['taxis'][t] = startyear+t/nperyear_out
    if (plot):
        os.system('mkdir -p '+self.rundir+'/../diagnostics')
        plt.plot(self.output['taxis'],self.output[var_out],'k', label=var_out)
        plot_observations(plt.gca(), self, var, units)
        plt.ylabel(var_out+' ('+units+')')
        plt.xlabel('Years')
        plt.legend()
        plt.tight_layout()
        plt.savefig(self.rundir+'/../diagnostics/plot_'+var_out+'_'+str(startyear)+'-'+str(endyear)+'.png')
        plt.close()
