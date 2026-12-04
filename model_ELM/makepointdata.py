#o!/usr/bin/env python
import re, os, sys, csv, time, math
import numpy as np
from netCDF4 import Dataset
from geopy.distance import geodesic
from scipy.spatial import KDTree
import xarray as xr

PEATLANDS_UPLAND_SOURCE_TOPOUNIT = 3
PEATLANDS_UPLAND_PFT_FRACTIONS = {
    2: 50.0,
    13: 50.0,
}


#Function to return the indices of the nearest grid cell centers for a list of points
def get_pointindices_list(self, mylat, mylon, lat_grid, lon_grid, mask_grid=[]):
    self.shift_lon=False
    if (max(lon_grid.flatten()) > 180):
        self.shift_lon = True
    lon_grid[lon_grid > 180] -=360
    points = list(zip(lat_grid.flatten(),lon_grid.flatten()))
    #If mask given, only append land points
    if (len(mask_grid) == len(lat_grid)):
        maskf = mask_grid.flatten()
        for index, point in enumerate(points):
            if (maskf[index] == 0):
                points[index]=(-999,-999)
    original_shape = lat_grid.shape
    tree = KDTree(points)
    index_out = []
    for p in range(0,len(mylat)):
        target_point = (mylat[p], mylon[p])
        tree = KDTree(points)
        distance, index = tree.query(target_point)
        nearest_point = points[index]
        distance_km = geodesic(target_point, nearest_point).kilometers
        if (distance_km < 250):
            if (len(original_shape) > 1 and min(original_shape) > 1):
                # Convert the flattened index to a 2D index (row, column)
                row, col = np.unravel_index(index, original_shape)  
                index_out.append((row, col))
            else:
                index_out.append(index)
        else:
            print('Warning: Nearest gridcell to ',target_point)
            print(   'is ', distance_km, 'km away.  Not including')
    return index_out

def get_pointindices_bbox(self, lat_bounds, lon_bounds, lat_grid, lon_grid, mask_grid=[]):
    #Function to return all indices with a rectangular lat/lon bounding box
    # Ensure lon is within the range [-180, 180]
    lon_grid[lon_grid > 180] -= 360
    lon_bounds[lon_bounds > 180] -=360
    # Flatten the lat and lon grids to create a list of points
    points = list(zip(lat_grid.flatten(), lon_grid.flatten()))
    original_shape = lat_grid.shape
    index_out = []
    #If mask given, only append land points
    if (len(mask_grid) == len(lat_grid)):
        maskf = mask_grid.flatten()
    else:
        maskf = np.ones([len(points)],int)
    # Loop through all points in the grid and check if they fall within the bounding box
    for index, (lat, lon) in enumerate(points):
        if lat_bounds[0] <= lat <= lat_bounds[1] and lon_bounds[0] <= lon <= lon_bounds[1] \
                and maskf[index] > 0:
            if (len(original_shape) > 1 and min(original_shape) > 1):
                # Convert the flattened index to a 2D index (row, col)
                row, col = np.unravel_index(index, original_shape)
                index_out.append((row, col))
            else:
                index_out.append(index)
    return index_out


def _case_option_bool(case_options, key, default=False):
    value = case_options.get(key, default)
    if isinstance(value, str):
        return value.strip().strip("'\"").lower() in ['true', '.true.', 't', '1', 'yes', 'y']
    return bool(value)


def _case_option_float(case_options, key, default=None):
    value = case_options.get(key, default)
    if value is None or value == '':
        return default
    return float(str(value).strip().strip("'\""))


def _case_option_values(case_options, key):
    value = case_options.get(key, '')
    if value == '':
        return []
    if isinstance(value, (list, tuple, np.ndarray)):
        return [float(v) for v in value]
    return [float(v.strip()) for v in str(value).strip().strip("'\"").split(',') if v.strip()]


def _normalize_lon(lon):
    lon = np.asarray(lon, dtype=float).copy()
    lon[lon > 180.0] -= 360.0
    return lon


def load_external_mask_source(self):
    """Load and cache an optional external spatial mask from case_options."""
    case_options = getattr(self, 'case_options', {})
    mask_file = str(case_options.get('external_mask_file', '')).strip().strip("'\"")
    if mask_file == '':
        return None
    if hasattr(self, '_external_mask_source'):
        cached = self._external_mask_source
        if cached.get('mask_file', '') == mask_file:
            return cached
    if not os.path.exists(mask_file):
        raise FileNotFoundError('external_mask_file does not exist: '+mask_file)

    with xr.open_dataset(mask_file, decode_times=False) as ds:
        mask_var = str(case_options.get('external_mask_var', '')).strip().strip("'\"")
        if mask_var == '':
            coord_names = {'lat', 'latitude', 'lon', 'longitude', 'LATIXY', 'LONGXY', 'xc', 'yc'}
            candidates = [
                name for name, var in ds.data_vars.items()
                if name not in coord_names and var.ndim >= 2
            ]
            if len(candidates) == 0:
                raise ValueError('No 2D mask variable found in '+mask_file)
            mask_var = candidates[0]
        if mask_var not in ds:
            raise KeyError('external_mask_var '+mask_var+' not found in '+mask_file)

        mask_data = ds[mask_var].squeeze().load()
        if mask_data.ndim != 2:
            raise ValueError(
                'external_mask_var '+mask_var+' must be 2D after squeeze; got '+
                str(mask_data.shape)
            )
        raw_values = np.asarray(mask_data.values)

        mask_values = _case_option_values(case_options, 'external_mask_values')
        if mask_values:
            mask = np.isin(raw_values, mask_values)
        else:
            mask_min = _case_option_float(case_options, 'external_mask_min', 0.5)
            mask_max = _case_option_float(case_options, 'external_mask_max', None)
            mask = raw_values >= mask_min
            if mask_max is not None:
                mask = np.logical_and(mask, raw_values <= mask_max)
        if _case_option_bool(case_options, 'external_mask_invert', False):
            mask = np.logical_not(mask)

        lat_name = str(case_options.get('external_mask_lat_var', '')).strip().strip("'\"")
        lon_name = str(case_options.get('external_mask_lon_var', '')).strip().strip("'\"")
        if lat_name == '':
            for candidate in ['LATIXY', 'yc', 'lat', 'latitude', 'LAT']:
                if candidate in ds:
                    lat_name = candidate
                    break
        if lon_name == '':
            for candidate in ['LONGXY', 'xc', 'lon', 'longitude', 'LON']:
                if candidate in ds:
                    lon_name = candidate
                    break
        if lat_name == '' or lon_name == '':
            raise KeyError(
                'Could not infer external mask latitude/longitude variables in '+mask_file+
                '; set external_mask_lat_var and external_mask_lon_var'
            )

        lat = np.asarray(ds[lat_name].squeeze().values, dtype=float)
        lon = np.asarray(ds[lon_name].squeeze().values, dtype=float)
        if lat.ndim == 1 and lon.ndim == 1:
            lon, lat = np.meshgrid(lon, lat)
        if lat.shape != mask.shape or lon.shape != mask.shape:
            raise ValueError(
                'External mask coordinate shape mismatch for '+mask_file+
                ': mask '+str(mask.shape)+', lat '+str(lat.shape)+', lon '+str(lon.shape)
            )

    source = {
        'mask_file': mask_file,
        'mask_var': mask_var,
        'mask': np.asarray(mask, dtype=bool),
        'lat': lat,
        'lon': _normalize_lon(lon),
    }
    source['tree'] = KDTree(list(zip(source['lat'].flatten(), source['lon'].flatten())))
    self._external_mask_source = source
    print(
        'Loaded external mask '+mask_var+' from '+mask_file+
        ' with '+str(int(np.count_nonzero(source['mask'])))+' active cells'
    )
    return source


def external_mask_for_grid(self, lat_grid, lon_grid):
    source = self.load_external_mask_source()
    if source is None:
        return None

    lat_target = np.asarray(lat_grid, dtype=float)
    lon_target = _normalize_lon(lon_grid)
    if lat_target.shape == source['mask'].shape:
        same_lat = np.allclose(lat_target, source['lat'], equal_nan=True)
        same_lon = np.allclose(lon_target, source['lon'], equal_nan=True)
        if same_lat and same_lon:
            return source['mask'].copy()

    target_points = list(zip(lat_target.flatten(), lon_target.flatten()))
    _, indices = source['tree'].query(target_points)
    return source['mask'].flatten()[indices].reshape(lat_target.shape)


def combined_external_mask(self, lat_grid, lon_grid, native_mask=[]):
    external = self.external_mask_for_grid(lat_grid, lon_grid)
    if external is None:
        return native_mask
    if len(native_mask) == len(lat_grid):
        native = np.asarray(native_mask) > 0
    else:
        native = np.ones(external.shape, dtype=bool)
    combined = np.logical_and(native, external)
    print(
        'External mask selected '+str(int(np.count_nonzero(combined)))+
        ' active cells after combining with the native domain mask'
    )
    return combined.astype(np.int32)


def apply_external_mask_to_domain(self, ds, latvar, lonvar):
    external = self.external_mask_for_grid(ds[latvar].values, ds[lonvar].values)
    if external is None:
        return ds
    ds = ds.load()
    if 'mask' in ds:
        combined = np.logical_and(np.asarray(ds['mask'].values) > 0, external)
        ds['mask'].values[:] = combined.astype(ds['mask'].dtype)
    else:
        combined = external
    if 'frac' in ds:
        ds['frac'].values[:] = np.where(combined, ds['frac'].values, 0.0)
    return ds


def apply_external_mask_to_surface(self, ds, latvar, lonvar):
    case_options = getattr(self, 'case_options', {})
    if not _case_option_bool(case_options, 'external_mask_zero_surface', False):
        return ds
    external = self.external_mask_for_grid(ds[latvar].values, ds[lonvar].values)
    if external is None:
        return ds
    ds = ds.load()
    spatial_dims = tuple(ds[latvar].dims)
    for var_name in [
        'PCT_NATVEG', 'PCT_GLACIER', 'PCT_LAKE', 'PCT_WETLAND',
        'PCT_URBAN', 'PCT_CROP', 'PCT_NAT_PFT', 'PCT_CFT',
    ]:
        if var_name not in ds:
            continue
        dims = ds[var_name].dims
        if not all(dim in dims for dim in spatial_dims):
            continue
        mask_shape = [1] * ds[var_name].ndim
        for i, dim in enumerate(spatial_dims):
            mask_shape[dims.index(dim)] = external.shape[i]
        ds[var_name].values[:] = np.where(
            external.reshape(mask_shape),
            ds[var_name].values,
            0.0
        )
    return ds


def subset_netcdf(self, index, input_file, output_file, keep2d=False):
    # Load the input NetCDF file
    original_ds = xr.open_dataset(input_file, mode='r')

    # Ensure index is always a list for consistent handling
    if not isinstance(index, list):
        index = [index]
    if len(index) == 0:
        original_ds.close()
        raise ValueError(f'No grid cells selected while subsetting {input_file}')

    # Check if index contains tuples (2D) or integers (1D)
    is_2d_index = len(index) > 0 and isinstance(index[0], (tuple, list))
    if is_2d_index:
        lat_indices = [lat for lat, lon in index]
        lon_indices = [lon for lat, lon in index]
    else:
        point_indices = np.asarray(index, dtype=int)

    if not is_2d_index:
        indexers = {}
        if 'ni' in original_ds.dims:
            indexers['ni'] = xr.DataArray(point_indices, dims='ni')
        if 'gridcell' in original_ds.dims:
            indexers['gridcell'] = xr.DataArray(point_indices, dims='gridcell')
        if indexers:
            ds_subset = original_ds.isel(indexers).load()
            original_ds.close()
            ds_subset.to_netcdf(output_file)
            ds_subset.close()
            return

    # Select the variable and apply subsetting if specified
    for var_name, var_data in original_ds.data_vars.items():
        if ('lsmlat' in var_data.dims and 'lsmlon' in var_data.dims):
            if is_2d_index:
              if keep2d:
                var_subset = var_data.isel(lsmlat=slice(min(lat_indices), max(lat_indices)+1),
                                           lsmlon=slice(min(lon_indices), max(lon_indices)+1))
              else:
                var_subset = var_data.isel(lsmlat=xr.DataArray(lat_indices, dims='gridcell'),
                                           lsmlon=xr.DataArray(lon_indices, dims='gridcell'))
            else:
                var_subset = var_data
        elif ('lat' in var_data.dims and 'lon' in var_data.dims):
            if is_2d_index:
              if keep2d:
                var_subset = var_data.isel(lat=slice(min(lat_indices), max(lat_indices)+1),
                                           lon=slice(min(lon_indices), max(lon_indices)+1))
              else:
                var_subset = var_data.isel(lat=xr.DataArray(lat_indices, dims='gridcell'),
                                           lon=xr.DataArray(lon_indices, dims='gridcell'))
            else:
                var_subset = var_data
        elif ('ni' in var_data.dims and 'nj' in var_data.dims):
              #Domain file
              if not is_2d_index:
                # Vector-domain files commonly have dimensions (nj=1, ni=ncell).
                # In that case bbox/list selection returns 1D ni indices; subset
                # ni directly and preserve nj so the domain and surfdata cell
                # counts remain consistent.
                var_subset = var_data.isel(ni=xr.DataArray(point_indices, dims='ni'))
              elif keep2d:
                # Use original 2D indexing
                var_subset = var_data.isel(nj=slice(min(lat_indices), max(lat_indices)+1),
                                           ni=slice(min(lon_indices), max(lon_indices)+1))
              else:
                # Flatten to 1D
                var_subset = var_data.isel(nj=xr.DataArray(lat_indices, dims='gridcell'),
                                           ni=xr.DataArray(lon_indices, dims='gridcell'))
                var_subset = var_subset.rename({'gridcell': 'ni'})
                var_subset = var_subset.expand_dims(dim={'nj': [1]})
                var_subset = var_subset.transpose('nj', ...)
        elif ('ni' in var_data.dims):
            # Domain corner/bounds variables such as xv(nv, ni) and yv(nv, ni)
            # also need ni subsetting. Leaving them untouched can force the
            # output domain back to the global/vector cell count.
            if is_2d_index:
                if keep2d:
                    var_subset = var_data.isel(ni=slice(min(lon_indices), max(lon_indices)+1))
                else:
                    var_subset = var_data.isel(ni=xr.DataArray(lon_indices, dims='ni'))
            else:
                var_subset = var_data.isel(ni=xr.DataArray(point_indices, dims='ni'))
        elif ('nj' in var_data.dims):
            if is_2d_index:
                if keep2d:
                    var_subset = var_data.isel(nj=slice(min(lat_indices), max(lat_indices)+1))
                else:
                    var_subset = var_data.isel(nj=xr.DataArray(lat_indices, dims='nj'))
            else:
                var_subset = var_data
        elif ('gridcell' in var_data.dims):
            #Source dataset is 1D, simply extract
            #var_subset = var_data.isel({gridcell: index})
            var_subset = var_data.isel(gridcell=index)
        else:
            var_subset = var_data
        var_subset.to_netcdf(output_file,mode='a' if var_name != list(original_ds.data_vars)[0] else 'w')
    original_ds.close()

def setpfts(self, ds, pct_pft, zerootherlandunits=True, year=None, first_bareground=False):
    #Set the PFTs as desired, zero out other landunits
    #If year is specified, set PCT_NAT_PFT for that year and all years after
    # Make a copy to avoid view assignment issues
    ds = ds.copy()
    ds, pct_pft = self.normalize_pct_nat_pft(ds, pct_pft)
    if year is not None and 'time' in ds.dims:
        # Find the time index for the specified year
        years = ds['time'].values
        # Handle different time formats (years since reference, actual years, etc.)
        if hasattr(ds['time'], 'units') and 'since' in ds['time'].units:
            # Convert from time units to actual years
            import pandas as pd
            time_dates = pd.to_datetime(ds['time'].values, unit='D', origin=ds['time'].units.split('since')[1].strip())
            actual_years = time_dates.year.values
        else:
            # Assume time values are already years
            actual_years = years.astype(int)
        # Find the index where year >= specified year
        year_indices = np.where(actual_years >= year)[0]
        if len(year_indices) == 0:
            print(f"Warning: Year {year} not found in dataset. No PFT changes applied.")
            return ds
        print(f"Setting PFT transition in year {year}")
        # Set PCT_NAT_PFT for the specified year and all years after
        for time_idx in year_indices:
            ds['PCT_NAT_PFT'][time_idx, :] = pct_pft.broadcast_like(ds['PCT_NAT_PFT'][time_idx, :])
    else:
        # Original behavior - set for all times/no time dimension
        ds['PCT_NAT_PFT'] = ds['PCT_NAT_PFT'] * 0 + pct_pft.broadcast_like(ds['PCT_NAT_PFT'])
        
    #Assume we want to zero the other land units
    if (zerootherlandunits):
        ds['PCT_NATVEG'] = ds['PCT_NATVEG'] * 0 + 100.0  # Use assignment instead of in-place
        #print('Zeroing out other landunits')
        nonveg=['PCT_WETLAND','PCT_LAKE','PCT_URBAN','PCT_CROP','PCT_GLACIER']
        for v in nonveg:
            if v in ds.variables:
                ds[v] = ds[v] * 0 + 0.0  # Use assignment instead of in-place

    if first_bareground:
        ds = self.set_first_topounit_bareground(ds)
    return ds


def set_first_topounit_bareground(self, ds):
    """Set the SPRUCE fen to Sphagnum or a configured Sphagnum/bare mix."""
    if 'PCT_NAT_PFT' not in ds:
        return ds
    arr = ds['PCT_NAT_PFT']
    dims = list(arr.dims)
    if 'topounit' not in dims or 'natpft' not in dims:
        return ds
    top_i = dims.index('topounit')
    nat_i = dims.index('natpft')
    idx_zero = [slice(None)] * arr.ndim
    idx_zero[top_i] = 0
    arr.values[tuple(idx_zero)] = 0.0
    idx_nat0 = [slice(None)] * arr.ndim
    idx_nat0[top_i] = 0
    idx_nat0[nat_i] = 0
    fen_moss_fraction = _case_option_float(
        getattr(self, 'case_options', {}), 'spruce_fen_moss_fraction', 100.0)
    if not 0.0 <= fen_moss_fraction <= 100.0:
        raise ValueError('spruce_fen_moss_fraction must be between 0 and 100 percent')
    arr.values[tuple(idx_nat0)] = 100.0 - fen_moss_fraction
    if fen_moss_fraction > 0.0:
        if arr.sizes['natpft'] <= 18:
            raise ValueError('SPRUCE fen moss requires PFT index 18 on the surface')
        idx_moss = idx_nat0.copy()
        idx_moss[nat_i] = 18
        arr.values[tuple(idx_moss)] = fen_moss_fraction
    return ds


def is_standalone_spruce_three_topounit_surface(self, ds):
    """Return true for the non-Peatlands SPRUCE HUM_HOL 3-topounit surface."""
    if self.is_peatlands_sitegroup() or not getattr(self, 'humhol', False):
        return False
    return self.is_spruce_three_topounit_surface(ds)


def is_spruce_three_topounit_surface(self, ds):
    """Return true for a SPRUCE HUM_HOL surface with boardwalk, hollow, hummock."""
    if not getattr(self, 'humhol', False):
        return False
    if 'SPR' not in str(getattr(self, 'site', '')):
        return False
    if 'PCT_NAT_PFT' not in ds or 'topounit' not in ds['PCT_NAT_PFT'].dims:
        return False
    return ds['PCT_NAT_PFT'].sizes['topounit'] == 3


def peatlands_target_topounits(self):
    """Return zero-based topounit indices that should receive site Peatlands PFTs."""
    if self.is_peatlands_upland_only():
        return [0]
    if not hasattr(self, 'siteinfo'):
        return []
    topoindex = int(str(self.siteinfo.get('topounit', -1)).strip().strip("'\""))
    if topoindex < 0:
        return []
    return [topoindex]


def is_peatlands_upland_only(self):
    value = getattr(self, 'case_options', {}).get('peatlands_upland_only', False)
    if isinstance(value, str):
        return value.strip().strip("'\"").lower() in ['true', '.true.', 't', '1', 'yes', 'y']
    return bool(value)


def peatlands_upland_source_topounit(self):
    value = getattr(self, 'case_options', {}).get(
        'peatlands_upland_topounit',
        PEATLANDS_UPLAND_SOURCE_TOPOUNIT
    )
    return int(str(value).strip().strip("'\""))


def peatlands_upland_pct_pft(self, natpft_size):
    pft_fractions = PEATLANDS_UPLAND_PFT_FRACTIONS.copy()
    case_options = getattr(self, 'case_options', {})
    if 'peatlands_upland_pft_fractions' in case_options:
        spec = case_options['peatlands_upland_pft_fractions']
        if isinstance(spec, str):
            spec = [value.strip() for value in spec.split(',')]
        if len(spec) % 2 != 0:
            raise ValueError('peatlands_upland_pft_fractions must be pft,pct pairs')
        pft_fractions = {}
        for i in range(0, len(spec), 2):
            pft_fractions[int(spec[i])] = float(spec[i + 1])
    elif 'peatlands_upland_pfts' in case_options:
        spec = case_options['peatlands_upland_pfts']
        if isinstance(spec, str):
            spec = [value.strip() for value in spec.split(',')]
        pft_indices = [int(value) for value in spec]
        if len(pft_indices) == 0:
            raise ValueError('peatlands_upland_pfts must include at least one PFT index')
        pct = 100.0 / len(pft_indices)
        pft_fractions = {pft_index: pct for pft_index in pft_indices}

    pct_values = np.zeros(natpft_size, dtype=float)
    for pft_index, pct in pft_fractions.items():
        if pft_index < 0 or pft_index >= natpft_size:
            raise ValueError(
                f'Peatlands upland PFT index {pft_index} is outside natpft size {natpft_size}'
            )
        pct_values[pft_index] = pct
    pct_sum = np.sum(pct_values)
    if pct_sum <= 0.0:
        raise ValueError('Peatlands upland PFT fractions must sum to a positive value')
    pct_values *= 100.0 / pct_sum
    return xr.DataArray(pct_values, dims=['natpft'])


def set_peatlands_site_pfts(self, ds, pct_pft, zerootherlandunits=True):
    """Set Peatlands site PFTs only on their requested topounit."""
    ds = ds.copy()
    if self.is_peatlands_upland_only():
        pct_pft = self.peatlands_upland_pct_pft(ds['PCT_NAT_PFT'].sizes['natpft'])
    ds, pct_pft = self.normalize_pct_nat_pft(ds, pct_pft)
    target_topounits = self.peatlands_target_topounits()
    if 'topounit' not in ds['PCT_NAT_PFT'].dims or len(target_topounits) == 0:
        return self.setpfts(ds, pct_pft, zerootherlandunits=zerootherlandunits)

    arr = ds['PCT_NAT_PFT']
    dims = list(arr.dims)
    top_i = dims.index('topounit')
    nat_i = dims.index('natpft')
    values = arr.values.copy()
    pct_values = pct_pft.values
    for topoindex in target_topounits:
        if topoindex < 0 or topoindex >= arr.sizes['topounit']:
            raise IndexError(
                f"Peatlands topounit index {topoindex} is outside surface topounit "
                f"dimension size {arr.sizes['topounit']}"
            )
        idx_zero = [slice(None)] * arr.ndim
        idx_zero[top_i] = topoindex
        target = values[tuple(idx_zero)]
        target[:] = 0.0
        nat_axis = nat_i if nat_i < top_i else nat_i - 1
        pct_shape = [1] * target.ndim
        pct_shape[nat_axis] = len(pct_values)
        target[:] = pct_values.reshape(pct_shape)
    if self.is_peatlands_upland_only():
        ds['PCT_NAT_PFT'].values[:] = values
        if (zerootherlandunits):
            ds['PCT_NATVEG'] = ds['PCT_NATVEG'] * 0 + 100.0
            nonveg=['PCT_WETLAND','PCT_LAKE','PCT_URBAN','PCT_CROP','PCT_GLACIER']
            for v in nonveg:
                if v in ds.variables:
                    ds[v] = ds[v] * 0 + 0.0
        return ds
    hollow_topounit = 1
    hummock_topounit = 2
    if arr.sizes['topounit'] > hummock_topounit:
        idx_hollow = [slice(None)] * arr.ndim
        idx_hummock = [slice(None)] * arr.ndim
        idx_hollow[top_i] = hollow_topounit
        idx_hummock[top_i] = hummock_topounit
        values[tuple(idx_hummock)] = values[tuple(idx_hollow)]
    upland_topounit = 3
    if arr.sizes['topounit'] > upland_topounit:
        idx_upland = [slice(None)] * arr.ndim
        idx_upland[top_i] = upland_topounit
        upland = values[tuple(idx_upland)]
        upland[:] = 0.0
        upland_shape = [1] * upland.ndim
        upland_shape[nat_axis] = arr.sizes['natpft']
        upland_pct_pft = self.peatlands_upland_pct_pft(arr.sizes['natpft']).values
        upland[:] = upland_pct_pft.reshape(upland_shape)
    ds['PCT_NAT_PFT'].values[:] = values

    if (zerootherlandunits):
        ds['PCT_NATVEG'] = ds['PCT_NATVEG'] * 0 + 100.0
        nonveg=['PCT_WETLAND','PCT_LAKE','PCT_URBAN','PCT_CROP','PCT_GLACIER']
        for v in nonveg:
            if v in ds.variables:
                ds[v] = ds[v] * 0 + 0.0
    if self.is_spruce_three_topounit_surface(ds):
        ds = self.set_first_topounit_bareground(ds)
    return ds


def normalize_pct_nat_pft(self, ds, pct_pft):
    """Make a site PFT vector compatible with the surface-data natpft axis."""
    if 'PCT_NAT_PFT' not in ds:
        raise KeyError('PCT_NAT_PFT not found in surface dataset')
    if 'natpft' not in ds['PCT_NAT_PFT'].sizes:
        raise KeyError('PCT_NAT_PFT does not have a natpft dimension')

    pct_values = pct_pft.values if hasattr(pct_pft, 'values') else pct_pft
    pct_values = np.asarray(pct_values, dtype=float)
    if pct_values.ndim != 1:
        raise ValueError(f'Expected 1D PCT_NAT_PFT vector, got shape {pct_values.shape}')

    target_natpft = ds['PCT_NAT_PFT'].sizes['natpft']
    if pct_values.size > target_natpft:
        if target_natpft == 17:
            ds = self.expand_surface_pft_dimensions(ds, target_size=pct_values.size)
            target_natpft = ds['PCT_NAT_PFT'].sizes['natpft']
        elif np.allclose(pct_values[target_natpft:], 0.0):
            pct_values = pct_values[:target_natpft]
        else:
            raise ValueError(
                f'Site PFT vector has {pct_values.size} entries but surface data has '
                f'natpft={target_natpft}; refusing to drop nonzero PFT fractions'
            )

    if pct_values.size < target_natpft:
        padded = np.zeros(target_natpft, dtype=float)
        padded[:pct_values.size] = pct_values
        pct_values = padded

    return ds, xr.DataArray(pct_values, dims=['natpft'])


def is_peatlands_sitegroup(self):
    sitegroup = str(getattr(self, 'sitegroup', '')).strip().strip("'\"")
    return sitegroup.lower() == 'peatlands'


def is_fluxnet_shuttle_peatlands_sitegroup(self):
    sitegroup = str(getattr(self, 'sitegroup', '')).strip().strip("'\"")
    return sitegroup.lower() == 'fluxnet_shuttle_peatlands'


def is_fluxnet_shuttle_two_bog_site(self):
    return (self.is_fluxnet_shuttle_peatlands_sitegroup() and
            'SPR' not in str(getattr(self, 'site', '')).upper() and
            getattr(self, 'humhol', False))


def fluxnet_shuttle_bog_geometry(self):
    """Provisional two-bog geometry; values can be supplied in the cfg."""
    options = getattr(self, 'peatland_topounit_options', {})
    defaults = {
        'hollow_fraction': 0.5,
        'relief_m': 0.15,
        'peat_depth_m': 3.0,
        'lateral_distance_m': 1.0,
        'drainage_outlet_depth_m': 0.4,
        'till_ksat_mm_per_day': 0.1,
    }
    unknown = set(options) - set(defaults)
    if unknown:
        raise ValueError('Unknown [peatland_topounits] setting(s): '+', '.join(sorted(unknown)))
    values = {key: float(options.get(key, default)) for key, default in defaults.items()}
    if not all(np.isfinite(value) for value in values.values()):
        raise ValueError('[peatland_topounits] values must be finite numbers')
    if not 0.0 < values['hollow_fraction'] < 1.0:
        raise ValueError('[peatland_topounits] hollow_fraction must be between 0 and 1')
    for key in ('relief_m', 'peat_depth_m', 'lateral_distance_m'):
        if values[key] <= 0.0:
            raise ValueError('[peatland_topounits] '+key+' must be positive')
    for key in ('drainage_outlet_depth_m', 'till_ksat_mm_per_day'):
        if values[key] < 0.0:
            raise ValueError('[peatland_topounits] '+key+' must be nonnegative')
    return values


def expand_surface_pft_dimension(self, ds, dim_name, target_size=22):
    """Map standard 17-PFT surface fields onto the peatland 22-PFT order."""
    if dim_name not in ds.sizes:
        return ds
    current_size = ds.sizes[dim_name]
    if current_size == target_size:
        return ds
    if current_size > target_size:
        raise ValueError(
            f"Cannot shrink {dim_name} dimension from {current_size} to {target_size}"
        )
    if current_size != 17:
        raise ValueError(
            f"Peatlands surface-data upgrade only supports {dim_name} 17 -> {target_size}; "
            f"found {dim_name}={current_size}"
        )

    print(f'Expanding {dim_name} dimension from {current_size} to {target_size}')
    ds = ds.load()
    expanded = xr.Dataset(attrs=dict(ds.attrs))

    for coord_name, coord in ds.coords.items():
        if coord_name == dim_name:
            expanded.coords[coord_name] = xr.DataArray(np.arange(target_size), dims=[dim_name])
        else:
            expanded.coords[coord_name] = coord.copy(deep=True)
    if dim_name not in expanded.coords:
        expanded.coords[dim_name] = xr.DataArray(np.arange(target_size), dims=[dim_name])

    # Peatland tree and shrub PFTs are inserted at 3, 5, and 14.  A plain
    # 17->22 array extension gives them the phenology, stem area, and height
    # of unrelated standard PFTs (for example, PFT 3 gets deciduous LAI).
    old_to_new = (0, 1, 2, 4, 6, 7, 8, 9, 10, 11, 12, 13, 15, 16, 17, 20, 21)
    peatland_prototypes = {3: 2, 5: 3, 14: 11}
    for var_name, var_data in ds.data_vars.items():
        if dim_name not in var_data.dims:
            expanded[var_name] = var_data.copy(deep=True)
            continue

        pft_axis = var_data.dims.index(dim_name)
        new_shape = list(var_data.shape)
        new_shape[pft_axis] = target_size
        new_values = np.zeros(new_shape, dtype=var_data.dtype)
        for old_pft, new_pft in enumerate(old_to_new):
            old_index = [slice(None)] * var_data.ndim
            new_index = [slice(None)] * var_data.ndim
            old_index[pft_axis] = old_pft
            new_index[pft_axis] = new_pft
            new_values[tuple(new_index)] = var_data.values[tuple(old_index)]
        if dim_name == 'lsmpft':
            for new_pft, old_pft in peatland_prototypes.items():
                old_index = [slice(None)] * var_data.ndim
                new_index = [slice(None)] * var_data.ndim
                old_index[pft_axis] = old_pft
                new_index[pft_axis] = new_pft
                new_values[tuple(new_index)] = var_data.values[tuple(old_index)]
        if dim_name == 'lsmpft' and var_name == 'MONTHLY_HEIGHT_TOP' and target_size > 18:
            # The source 17-PFT surface has no Sphagnum canopy height. Give
            # the added moss PFT (18) a 10-cm height for SP aerodynamics.
            moss_index = [slice(None)] * var_data.ndim
            moss_index[pft_axis] = 18
            new_values[tuple(moss_index)] = 0.10
        expanded[var_name] = xr.DataArray(new_values, dims=var_data.dims, attrs=var_data.attrs)

    ds.close()
    return expanded


def expand_surface_pft_dimensions(self, ds, target_size=22):
    """Expand Peatlands surface PFT dimensions used by ELM surface files."""
    for dim_name in ('natpft', 'lsmpft'):
        ds = self.expand_surface_pft_dimension(ds, dim_name, target_size=target_size)
    return ds


def expand_natpft_dimension(self, ds, target_natpft=22):
    """Backward-compatible wrapper for older call sites."""
    return self.expand_surface_pft_dimension(ds, 'natpft', target_size=target_natpft)


def spruce_topounit_fractions():
    """Return frustum, hollow, and hummock fractions for a SPRUCE corral."""
    open_bog_fraction = 66.4 / 114.8
    return [48.4 / 114.8,
            open_bog_fraction * 0.34,
            open_bog_fraction * 0.66]


def prepare_peatlands_surface_data(self, ds, latvar, lonvar):
    """Upgrade a standard surface file for the Peatlands sitegroup when needed."""
    if self.is_fluxnet_shuttle_peatlands_sitegroup():
        ds = self.expand_surface_pft_dimensions(ds, target_size=22)
        if self.is_fluxnet_shuttle_two_bog_site() and 'topounit' not in ds.sizes:
            geometry = self.fluxnet_shuttle_bog_geometry()
            hollow_elev = float(self.siteinfo['elev'])
            relief = geometry['relief_m']
            peat_depth = geometry['peat_depth_m']
            hollow_fraction = geometry['hollow_fraction']
            till_ksat = geometry['till_ksat_mm_per_day'] / 86400.0
            outlet = geometry['drainage_outlet_depth_m']
            ds = self.add_topounit_dimension(
                ds, latvar, lonvar, num_topounits=2,
                fracarea=[hollow_fraction, 1.0 - hollow_fraction],
                elevations=[hollow_elev, hollow_elev + relief],
                distances=[0.0, geometry['lateral_distance_m']],
                is_bog=[1, 1], peat_depth=[peat_depth, peat_depth + relief],
                till_ksat=[till_ksat, till_ksat],
                drainage_outlet_depth=[outlet, outlet],
            )
            targets = np.zeros(ds['TopounitIsBog'].shape, dtype=np.int32)
            targets[1, ...] = 1  # One-based target: hummock -> hollow.
            for name, description in (
                    ('TopounitRegionalTarget', 'regional aquifer target'),
                    ('TopounitSurfaceTarget', 'surface runoff target')):
                ds[name] = xr.DataArray(targets.copy(),
                    dims=ds['TopounitIsBog'].dims,
                    attrs={'long_name': description, 'units': 'one-based topounit index; 0=no target'})
            ds.attrs['topounit_order'] = '1=bog_hollow, 2=bog_hummock'
            ds.attrs['topounit_geometry_source'] = (
                'provisional OLMT defaults and [peatland_topounits] cfg overrides; '
                'not site measurements')
        return ds
    if not self.is_peatlands_sitegroup():
        return ds

    if 'topounit' not in ds.sizes:
        base_elev = self.siteinfo['elev'] if hasattr(self, 'siteinfo') and 'elev' in self.siteinfo else 0.0
        if self.is_peatlands_upland_only():
            print('Adding upland-only Peatlands surface metadata')
            ds = self.add_topounit_dimension(
                ds, latvar, lonvar, num_topounits=1,
                fracarea=[1.0], elevations=[base_elev + 10.0], distances=[300],
                is_bog=[0], peat_depth=[0.0], till_ksat=[0.0]
            )
            ds.attrs['topounit_order'] = '1=upland_high'
            ds.attrs['topounit_fraction_default'] = 'upland=1.0'
            ds.attrs['topounit_source_index'] = str(self.peatlands_upland_source_topounit())
        elif 'SPR' in str(getattr(self, 'site', '')) and getattr(self, 'humhol', False):
            print('Adding SPRUCE 3-topounit Peatlands surface metadata')
            # Hanson et al. enclosure geometry: 48.4 m2 frustum shadow and
            # 66.4 m2 open bog within the 114.8 m2 corral. Preserve the
            # measured 34:66 hollow:hummock split within the open bog.
            fracarea = spruce_topounit_fractions()
            elevations = [464.95, 465.0, 465.15]
            distances = [0, 3, 1]
            is_bog = [0, 1, 1]
            bog_peat_interface_elev = elevations[1] - 3.0
            peat_depth = [elev - bog_peat_interface_elev for elev in elevations]
            till_ksat = [0.0, 0.1/86400.0, 0.1/86400.0]
            drainage_outlet_depth = [0.4, 0.4, 0.4]
            acrotelm_base_elev = elevations[1] - 0.30
            acrotelm_depth = [elev - acrotelm_base_elev for elev in elevations]
            ds = self.add_topounit_dimension(
                ds, latvar, lonvar, num_topounits=3,
                fracarea=fracarea, elevations=elevations, distances=distances,
                is_bog=is_bog, peat_depth=peat_depth, till_ksat=till_ksat,
                drainage_outlet_depth=drainage_outlet_depth,
                acrotelm_depth=acrotelm_depth
            )
            ds.attrs['topounit_order'] = (
                '1=boardwalk_fen_bareground, 2=bog_hollow, 3=bog_hummock')
            ds.attrs['topounit_fraction_default'] = (
                'boardwalk_fen=0.421603, bog_hollow=0.196655, bog_hummock=0.381742')
            ds.attrs['peatland_drainage_outlet'] = '0.40 m below bog hollow surface'
            ds.attrs['peatland_acrotelm_boundary'] = (
                'McFarlane-constrained common elevation 0.30 m below bog hollow surface')
        else:
            print('Adding default 4-topounit Peatlands surface metadata')
            fracarea = [0.25, 0.25, 0.25, 0.25]
            elevations = [base_elev, base_elev + 2.925, base_elev + 3.075, base_elev + 10.0]
            distances = [0, 150, 1, 300]
            is_bog = [0, 1, 1, 0]
            peat_depth = [2.0, 3.0, 3.0, 0.0]
            till_ksat = [0.0, 0.1/86400.0, 0.1/86400.0, 0.0]
            ds = self.add_topounit_dimension(
                ds, latvar, lonvar, num_topounits=4,
                fracarea=fracarea, elevations=elevations, distances=distances,
                is_bog=is_bog, peat_depth=peat_depth, till_ksat=till_ksat
            )
            ds.attrs['topounit_order'] = '1=fen_low_outlet, 2=bog_hollow, 3=bog_hummock, 4=upland_high'
            ds.attrs['topounit_fraction_default'] = 'fen=0.25, bog_hollow=0.25, bog_hummock=0.25, upland=0.25'
    elif self.is_peatlands_upland_only():
        source_topounit = self.peatlands_upland_source_topounit()
        if source_topounit < 0 or source_topounit >= ds.sizes['topounit']:
            raise IndexError(
                f"Peatlands upland topounit index {source_topounit} is outside "
                f"surface topounit dimension size {ds.sizes['topounit']}"
            )
        print(f'Keeping only Peatlands upland topounit {source_topounit}')
        ds = ds.isel(topounit=[source_topounit]).copy()
        ds = ds.assign_coords(topounit=xr.DataArray(np.arange(1), dims=['topounit']))
        if 'TopounitFracArea' in ds:
            ds['TopounitFracArea'] = ds['TopounitFracArea'] * 0 + 1.0
        if 'topoPerGrid' in ds:
            ds['topoPerGrid'] = ds['topoPerGrid'] * 0 + 1
        if 'TopounitAveElv' in ds:
            upland_elev = ds['TopounitAveElv'].isel(topounit=0, drop=True)
            ds['TOPO2'] = upland_elev.copy(deep=True)
            ds['MaxTopounitElv'] = upland_elev.copy(deep=True)
        ds.attrs['topounit_order'] = '1=upland_high'
        ds.attrs['topounit_fraction_default'] = 'upland=1.0'
        ds.attrs['topounit_source_index'] = str(source_topounit)

    ds = self.expand_surface_pft_dimensions(ds, target_size=22)
    return ds

            
def makepointdata(self, filename, pft=-1, mylat=[], mylon=[]):
    #Extract surface, domain, or pftdyn data from a given regional or global file.
    #If mylat and mylon are empty, it will use self.lat_bounds and self.lon_bounds to extract.
    mydata = Dataset(filename,'r')
    lonvar = 'LONGXY'
    latvar = 'LATIXY'
    #Figure out which type of file
    isdomain=False
    ispftdyn=False
    modifysurfdat=False
    if ('domain' in filename.split('/')[-1]):
        print('Creating domain data from ', filename)
        lonvar = 'xc'
        latvar = 'yc'
        infile  = self.domain_global
        outfile = self.case_input_path('domain.nc')
        #Save mask for other datasets
        self.mask_grid = self.combined_external_mask(
            mydata[latvar][:], mydata[lonvar][:], native_mask=mydata['mask'][:].copy()
        )
        isdomain=True
    elif ('landuse' in filename.split('/')[-1] or 'pftdyn' in filename.split('/')[-1]):
        infile = self.pftdyn_global
        outfile = self.case_input_path('surfdata.pftdyn.nc')
        print('Creating land use data from ', filename)
        ispftdyn=True
    else:
        infile = self.surfdata_global
        outfile = self.case_input_path('surfdata.nc')
        print('Creating surface data from ', filename)
        if hasattr(self, 'add_surfdata') and self.add_surfdata:
            modifysurfdat=True

    selection_mask = self.mask_grid
    if (not isdomain and self.load_external_mask_source() is not None):
        selection_mask = self.external_mask_for_grid(
            mydata[latvar][:], mydata[lonvar][:]
        ).astype(np.int32)
    
    #Get the site lat/lon
    if (self.site != ''):
        mylat = np.array([self.siteinfo['lat']])
        mylon = np.array([self.siteinfo['lon']])
        mylon[mylon > 180] -= 360
        index = self.get_pointindices_list(mylat, mylon, mydata[latvar][:],
                mydata[lonvar][:], mask_grid=selection_mask)
        self.subset_netcdf(index, infile,  outfile)
        ds = xr.open_dataset(outfile, mode='r+')
        if (isdomain):
            ds = self.apply_external_mask_to_domain(ds, latvar, lonvar)
        elif (not ispftdyn):
            ds = self.apply_external_mask_to_surface(ds, latvar, lonvar)

        if ((self.is_peatlands_sitegroup() or self.is_fluxnet_shuttle_peatlands_sitegroup())
                and not isdomain):
            ds = self.prepare_peatlands_surface_data(ds, latvar, lonvar)
        
        # Handle HumHol topounit dimension
        if (self.humhol and not self.is_peatlands_sitegroup() and
                not self.is_fluxnet_shuttle_two_bog_site() and not isdomain):
            if ('SPR' in self.site):
                # SPRUCE is represented as three topounits:
                # 1) boardwalk/fen bare ground, 2) bog hollow, 3) bog hummock.
                # The fen and bog units share a common peat/till interface set
                # 3 m below the hollow surface, so topounit peat depth follows
                # each unit's microtopographic offset.
                # Hanson et al. enclosure geometry: 48.4 m2 frustum shadow
                # and 66.4 m2 open bog within the 114.8 m2 corral. Preserve
                # the measured 34:66 hollow:hummock split in the open bog.
                fracarea = spruce_topounit_fractions()
                elevations = [464.95,465.0,465.15]   # boardwalk/fen, hollow, hummock
                distances = [0, 3, 1]  # distance to next lower adjacent topounit (m)
                is_bog = [0, 1, 1]
                bog_peat_interface_elev = elevations[1] - 3.0
                peat_depth = [elev - bog_peat_interface_elev for elev in elevations]
                till_ksat = [0.0, 0.1/86400.0, 0.1/86400.0]  # mm/s
                drainage_outlet_depth = [0.4, 0.4, 0.4]
                acrotelm_base_elev = elevations[1] - 0.30
                acrotelm_depth = [elev - acrotelm_base_elev for elev in elevations]
                ds = self.add_topounit_dimension(ds, latvar, lonvar, num_topounits=3, \
                        fracarea=fracarea, elevations=elevations, distances=distances, \
                        is_bog=is_bog, peat_depth=peat_depth, till_ksat=till_ksat, \
                        drainage_outlet_depth=drainage_outlet_depth, \
                        acrotelm_depth=acrotelm_depth)
            else:
                fracarea = [0.5,0.5]
                elevations = [self.siteinfo['elev'], self.siteinfo['elev']+0.15]
                distances = [0, 1]
                #Default fractional areas and elevations
                ds = self.add_topounit_dimension(ds, latvar, lonvar, num_topounits=2, fracarea=fracarea, elevations=elevations, distances=distances)
        if (not isdomain):
            #Set site PFT and soil texture
            if (sum(self.siteinfo['PCT_NAT_PFT']) > 0):
                pct_nat_pft = xr.DataArray(self.siteinfo['PCT_NAT_PFT'], dims=['natpft'])
                if self.is_standalone_spruce_three_topounit_surface(ds):
                    #Set up as 3 topounits, 1 bareground and 2 with the specified PFT fractions
                    ds = self.setpfts(ds, pct_nat_pft, first_bareground=True)  
                elif self.is_peatlands_sitegroup():
                    ds = self.set_peatlands_site_pfts(ds, pct_nat_pft)
                else:
                    ds = self.setpfts(ds, pct_nat_pft)
            if (pft >=0):
                npfts = ds['PCT_NAT_PFT'].sizes['natpft']
                #Overrite site info
                pct_pft = np.zeros(npfts, float)
                pct_pft[pft] = 100.0
                pct_nat_pft = xr.DataArray(pct_pft, dims=['natpft'])
                # For SPRUCE HUM_HOL, reserve topounit 1 for boardwalk/fen
                # bare ground rather than assigning the selected vegetation
                # PFT there.
                if self.is_standalone_spruce_three_topounit_surface(ds):
                    ds = self.setpfts(ds, pct_nat_pft, first_bareground=True)
                elif self.is_peatlands_sitegroup():
                    ds = self.set_peatlands_site_pfts(ds, pct_nat_pft)
                else:
                    ds = self.setpfts(ds, pct_nat_pft)
            print('Setting PFT_NAT_PFT to: ', self.siteinfo['PCT_NAT_PFT'])
            if (not ispftdyn):
                if (self.siteinfo['PCT_SAND'] >= 0):
                    # Use .values to modify underlying data directly
                    ds['PCT_SAND'].values[:] = self.siteinfo['PCT_SAND']
                    print('Setting %SAND to ',self.siteinfo['PCT_SAND'])
                if (self.siteinfo['PCT_CLAY'] >= 0):
                    ds['PCT_CLAY'].values[:] = self.siteinfo['PCT_CLAY']
                    print('Setting $CLAY to ',self.siteinfo['PCT_CLAY'])
                # SPRUCE-specific soil overrides must not be applied to other
                # peatland sites such as Barrow merely because they use topounits.
                if self.humhol and 'SPR' in str(self.site).upper():
                  print('Setting SPRUCE organic, soil order and P variables')
                  ds['ORGANIC'].values[0:9,:] = 130.
                  ds['ORGANIC'].values[9,:] = 65.
                  ds['SOIL_ORDER'].values[:] = 3
                  ds['LABILE_P'].values[:] = 1.0
                  ds['APATITE_P'].values[:] = 0.1
                  ds['SECONDARY_P'].values[:] = 1.0
                  ds['OCCLUDED_P'].values[:] = 1.0
            else:  #handle land use transitions
                #zero harvest
                ds['HARVEST_VH1'].values[:] = 0.0
                ds['HARVEST_VH2'].values[:] = 0.0
                ds['HARVEST_SH1'].values[:] = 0.0
                ds['HARVEST_SH2'].values[:] = 0.0
                ds['HARVEST_SH3'].values[:] = 0.0
                #Apply transitions if given
                years = ds['time'].values
                for year in self.siteinfo['transitions'].keys():
                    #Set PFTS for this year and all subsequent years
                    pct_nat_pft = xr.DataArray(self.siteinfo['transitions'][year]['PCT_NAT_PFT'], dims=['natpft'])
                    if (_case_option_bool(getattr(self, 'case_options', {}),
                                          'use_moss_understory') and
                            self.is_spruce_three_topounit_surface(ds) and
                            pct_nat_pft.sizes['natpft'] > 18):
                        # The site transition describes moss as physical PFT
                        # cover. Understory moss instead occupies a separate
                        # column BGC state, so keep only the vascular fractions
                        # on the hollow and hummock and renormalize them.
                        pct_nat_pft = pct_nat_pft.copy()
                        pct_nat_pft.values[18] = 0.0
                        vascular_total = float(pct_nat_pft.sum())
                        if vascular_total <= 0.0:
                            raise ValueError('SPRUCE understory transition has no vascular cover')
                        pct_nat_pft = pct_nat_pft * (100.0 / vascular_total)
                    if self.is_spruce_three_topounit_surface(ds):
                        #Set up as 3 topounits, 1 bareground and 2 with the specified PFT fractions
                        ds = self.setpfts(ds, pct_nat_pft, first_bareground=True, year=int(year))
                    else:
                        ds = self.setpfts(ds, pct_nat_pft, year=int(year))
                    #Set harvest for this year
                    year_indices = np.where(years == int(year))[0]
                    ds['HARVEST_VH1'].values[year_indices] = self.siteinfo['transitions'][year]['HARVEST']
            if self.is_spruce_three_topounit_surface(ds):
                ds = self.set_first_topounit_bareground(ds)

        if (self.shift_lon):
            mylon[mylon < 0] +=360
        ds[latvar].values[:] = mylat
        ds[lonvar].values[:] = mylon
        ds.to_netcdf(outfile+'.tmp')
        ds.close()
        os.system('mv '+outfile+'.tmp '+outfile)
        if (modifysurfdat):
            print('Modifying surface data with user-specified modifications')
            self.modify_ncinput_file(outfile, self.add_surfdata, file_description="surface data")
    
    elif (len(self.point_list) > 0):
        # If only one point and humhol is True, add topounit dimension instead of duplicating
        if len(self.point_list) == 1 and getattr(self, 'humhol', False):
            point_lats = np.array([self.point_list[0][0]])
            point_lons = np.array([self.point_list[0][1]])
        else:
            point_lats = np.array([lat for lat, lon in self.point_list])
            point_lons = np.array([lon for lat, lon in self.point_list])
        point_lons[point_lons > 180] -= 360
        index = self.get_pointindices_list(point_lats, point_lons, mydata[latvar][:], \
                mydata[lonvar][:], mask_grid=selection_mask)
        self.subset_netcdf(index, infile,  outfile, keep2d = False)
        ds = xr.open_dataset(outfile, mode='r+')
        if (isdomain):
            ds = self.apply_external_mask_to_domain(ds, latvar, lonvar)
        elif (not ispftdyn):
            ds = self.apply_external_mask_to_surface(ds, latvar, lonvar)

        if ((self.is_peatlands_sitegroup() or self.is_fluxnet_shuttle_peatlands_sitegroup())
                and not isdomain):
            ds = self.prepare_peatlands_surface_data(ds, latvar, lonvar)
        
        # Handle HumHol topounit dimension for point_list case
        if (len(self.point_list) == 1 and getattr(self, 'humhol', False) and
                not self.is_peatlands_sitegroup() and
                not self.is_fluxnet_shuttle_two_bog_site() and not isdomain):
            print('Adding topounit dimension for HumHol point case')
            ds = self.add_topounit_dimension(ds, latvar, lonvar, num_topounits=2)
        
        if (not isdomain):
            if (pft >=0):
                npfts = ds['PCT_NAT_PFT'].sizes['natpft']
                #Overrite site info
                pct_pft = np.zeros(npfts, float)
                pct_pft[pft] = 100.0
                pct_nat_pft = xr.DataArray(pct_pft, dims=['natpft'])
                ds = self.setpfts(ds, pct_nat_pft);
            if (self.humhol and len(self.point_list) == 1):
                #If humhol, zero other land units but keep nat pfts as is
                pct_nat_pft = ds['PCT_NAT_PFT']
                ds = self.setpfts(ds, pct_nat_pft);
        
        if (self.shift_lon):
            point_lons[point_lons < 0] +=360
        ds[latvar][:] = point_lats
        ds[lonvar][:] = point_lons
        ds.to_netcdf(outfile+'.tmp')
        ds.close()
        os.system('mv '+outfile+'.tmp '+outfile)
        if (modifysurfdat):
            print('Modifying surface data with user-specified modifications')
            self.modify_ncinput_file(outfile, self.add_surfdata, file_description="surface data")
    else:  #USe lat lon bounding box
        if (self.lat_bounds[1]-self.lat_bounds[0] < 180 and self.lon_bounds[1]-self.lon_bounds[0] < 360):
            index = self.get_pointindices_bbox(self.lat_bounds, self.lon_bounds, mydata[latvar][:], mydata[lonvar][:], \
                mask_grid=selection_mask)
            keep2d_subset = len(index) > 0 and isinstance(index[0], (tuple, list))
            self.subset_netcdf(index, infile,  outfile, keep2d=keep2d_subset)
            if (isdomain or (not ispftdyn and _case_option_bool(getattr(self, 'case_options', {}),
                    'external_mask_zero_surface', False))):
                ds = xr.open_dataset(outfile, mode='r+')
                if (isdomain):
                    ds = self.apply_external_mask_to_domain(ds, latvar, lonvar)
                else:
                    ds = self.apply_external_mask_to_surface(ds, latvar, lonvar)
                ds.to_netcdf(outfile+'.tmp')
                ds.close()
                os.system('mv '+outfile+'.tmp '+outfile)
            if ((self.is_peatlands_sitegroup() or self.is_fluxnet_shuttle_peatlands_sitegroup())
                    and not isdomain):
                ds = xr.open_dataset(outfile, mode='r+')
                ds = self.prepare_peatlands_surface_data(ds, latvar, lonvar)
                ds.to_netcdf(outfile+'.tmp')
                ds.close()
                os.system('mv '+outfile+'.tmp '+outfile)
            if (modifysurfdat):
                print('Modifying surface data with user-specified modifications')
                self.modify_ncinput_file(outfile, self.add_surfdata, file_description="surface data")
        else:
            print('Global simulation requested.  Using original file.')
            if (isdomain):
                self.mask_grid = self.combined_external_mask(
                    mydata[latvar][:], mydata[lonvar][:], native_mask=mydata['mask'][:].copy()
                )
            else:
                self.mask_grid=[]
            os.system('cp '+infile+' '+outfile)
            if (isdomain or (not ispftdyn and _case_option_bool(getattr(self, 'case_options', {}),
                    'external_mask_zero_surface', False))):
                ds = xr.open_dataset(outfile, mode='r+')
                if (isdomain):
                    ds = self.apply_external_mask_to_domain(ds, latvar, lonvar)
                else:
                    ds = self.apply_external_mask_to_surface(ds, latvar, lonvar)
                ds.to_netcdf(outfile+'.tmp')
                ds.close()
                os.system('mv '+outfile+'.tmp '+outfile)
            if ((self.is_peatlands_sitegroup() or self.is_fluxnet_shuttle_peatlands_sitegroup())
                    and not isdomain):
                ds = xr.open_dataset(outfile, mode='r+')
                ds = self.prepare_peatlands_surface_data(ds, latvar, lonvar)
                ds.to_netcdf(outfile+'.tmp')
                ds.close()
                os.system('mv '+outfile+'.tmp '+outfile)


def add_topounit_dimension(self, ds, latvar, lonvar, num_topounits=2, fracarea=None, \
        elevations=None, distances=None, is_bog=None, peat_depth=None, till_ksat=None,
        drainage_outlet_depth=None, acrotelm_depth=None):
    """
    Add topounit dimension and related variables for topographic simulations
    
    Parameters:
    -----------
    ds : xarray.Dataset
        Input dataset to modify
    latvar : str
        Name of latitude variable
    lonvar : str
        Name of longitude variable
    num_topounits : int, optional
        Number of topounits to create (default: 2)
    fracarea : array-like, optional
        Fractional areas for each topounit (must sum to 1.0)
        If None, equal areas will be used
    elevations : array-like, optional
        Elevations for each topounit (in meters asl)
        If None, default elevations will be generated
    distances : array-like, optional
        Lateral distance to the next lower adjacent topounit (m)
    is_bog : array-like, optional
        Integer flags for bog topounits, where 1=bog and 0=non-bog
    peat_depth : array-like, optional
        Peat depth above restrictive till for each topounit (m)
    till_ksat : array-like, optional
        Restrictive till saturated conductivity for each topounit (mm/s)
    drainage_outlet_depth : array-like, optional
        Depth of the shared peatland drainage outlet below the hollow surface (m)
    acrotelm_depth : array-like, optional
        Prescribed acrotelm depth below each local topounit surface (m).
        Zero retains the prognostic water-table-derived boundary.
        
    Returns:
    --------
    xarray.Dataset
        Modified dataset with topounit dimension and variables
    """
    print(f'Adding topounit dimension for {num_topounits} topounits')
    
    # Validate and set default fracarea
    if fracarea is None:
        fracarea = np.full(num_topounits, 1.0/num_topounits)
    else:
        fracarea = np.array(fracarea)
        if len(fracarea) != num_topounits:
            raise ValueError(f"fracarea length ({len(fracarea)}) must equal num_topounits ({num_topounits})")
        if not np.isclose(np.sum(fracarea), 1.0):
            raise ValueError(f"fracarea must sum to 1.0, got {np.sum(fracarea)}")
    
    # Validate and set default elevations
    if elevations is None:
        # Generate default elevations: base elevation + incremental differences
        base_elv = 100.0
        elevations = np.array([base_elv + i*5.0 for i in range(num_topounits)])
    else:
        elevations = np.array(elevations)
        if len(elevations) != num_topounits:
            raise ValueError(f"elevations length ({len(elevations)}) must equal num_topounits ({num_topounits})")

    # Validate and set default lateral distances
    if distances is None:
        # Default lateral distances (meters): zeros
        distances = np.zeros(num_topounits)
    else:
        distances = np.array(distances)
        if len(distances) != num_topounits:
            raise ValueError(f"distances length ({len(distances)}) must equal num_topounits ({num_topounits})")

    # Optional peatland metadata used by the E3SM-Peatlands branch.
    if is_bog is None:
        is_bog = np.zeros(num_topounits, dtype=int)
    else:
        is_bog = np.array(is_bog, dtype=int)
        if len(is_bog) != num_topounits:
            raise ValueError(f"is_bog length ({len(is_bog)}) must equal num_topounits ({num_topounits})")

    if peat_depth is None:
        peat_depth = np.zeros(num_topounits)
    else:
        peat_depth = np.array(peat_depth)
        if len(peat_depth) != num_topounits:
            raise ValueError(f"peat_depth length ({len(peat_depth)}) must equal num_topounits ({num_topounits})")

    if till_ksat is None:
        till_ksat = np.zeros(num_topounits)
    else:
        till_ksat = np.array(till_ksat)
        if len(till_ksat) != num_topounits:
            raise ValueError(f"till_ksat length ({len(till_ksat)}) must equal num_topounits ({num_topounits})")

    if drainage_outlet_depth is None:
        drainage_outlet_depth = np.zeros(num_topounits)
    else:
        drainage_outlet_depth = np.array(drainage_outlet_depth)
        if len(drainage_outlet_depth) != num_topounits:
            raise ValueError(
                "drainage_outlet_depth length "
                f"({len(drainage_outlet_depth)}) must equal num_topounits ({num_topounits})"
            )
        if np.any(drainage_outlet_depth < 0.0):
            raise ValueError("drainage_outlet_depth values must be nonnegative")

    if acrotelm_depth is None:
        acrotelm_depth = np.zeros(num_topounits)
    else:
        acrotelm_depth = np.array(acrotelm_depth)
        if len(acrotelm_depth) != num_topounits:
            raise ValueError(
                "acrotelm_depth length "
                f"({len(acrotelm_depth)}) must equal num_topounits ({num_topounits})"
            )
        if np.any(acrotelm_depth < 0.0):
            raise ValueError("acrotelm_depth values must be nonnegative")
        prescribed = acrotelm_depth > 0.0
        if np.any(acrotelm_depth[prescribed] > peat_depth[prescribed]):
            raise ValueError("positive acrotelm_depth values must not exceed peat_depth")
    
    # Load the dataset into memory first
    ds = ds.load()
    
    # Create new dataset with topounit dimension
    new_ds = xr.Dataset()
    new_ds.coords['topounit'] = xr.DataArray(np.arange(num_topounits), dims=['topounit'])
    
    # Copy all existing dimensions and coordinates
    for dim_name, dim_size in ds.sizes.items():  # Changed from ds.dims to ds.sizes
        if dim_name not in new_ds.sizes:
            # Force copy by converting to numpy and back
            coord_data = ds.coords[dim_name].values
            new_ds.coords[dim_name] = xr.DataArray(coord_data, dims=ds.coords[dim_name].dims, 
                                                   attrs=ds.coords[dim_name].attrs)
    
    # Process each variable
    for var_name, var_data in ds.data_vars.items():
        if var_name in [latvar, lonvar]:
            # Keep lat/lon as is (single gridcell) but force copy
            data_values = var_data.values.copy()
            new_ds[var_name] = xr.DataArray(data_values, dims=var_data.dims, attrs=var_data.attrs)
        elif any(dim in var_data.dims for dim in ['lsmlat', 'lsmlon', 'gridcell']):
            # Only expand variables that have spatial dimensions
            dims = list(var_data.dims)
            # Insert topounit in the correct position in the original dimensions
            if 'gridcell' in dims:
                # For gridcell: topounit should be second to last
                insert_pos = -1
            elif any(dim in dims for dim in ['lsmlat', 'lsmlon']):
                # For lsmlat/lsmlon: topounit should be third to last
                insert_pos = -2
            else:
                # Default: add at the end
                insert_pos = len(dims)
            dims.insert(insert_pos, 'topounit')
            
            # Create new variable with topounit dimension - force copy
            original_data = var_data.values
            # Expand the numpy array manually to avoid views
            expanded_shape = list(original_data.shape)
            insert_axis = insert_pos if insert_pos >= 0 else max(0, len(expanded_shape) + insert_pos)
            expanded_shape.insert(insert_axis, num_topounits)
            expanded_data = np.expand_dims(original_data, axis=insert_axis)
            expanded_data = np.broadcast_to(expanded_data, expanded_shape)
            expanded_data = expanded_data.copy()  # Force a copy to make it writable
            new_ds[var_name] = xr.DataArray(expanded_data, dims=dims, attrs=var_data.attrs)
        else:
            # Keep other variables unchanged but force copy
            data_values = var_data.values.copy()
            new_ds[var_name] = xr.DataArray(data_values, dims=var_data.dims, attrs=var_data.attrs)
    
    # Add topographic variables
    print('Adding topographic variables')
    # Get grid dimensions
    if 'gridcell' in new_ds.sizes:  # Changed from new_ds.dims to new_ds.sizes
        grid_dims = ['gridcell']
        grid_size = new_ds.sizes['gridcell']
    elif 'lsmlat' in new_ds.sizes and 'lsmlon' in new_ds.sizes:  # Changed from new_ds.dims to new_ds.sizes
        grid_dims = ['lsmlat', 'lsmlon']
        lat_size = new_ds.sizes['lsmlat']
        lon_size = new_ds.sizes['lsmlon']
        grid_size = lat_size * lon_size
    else:
        grid_dims = ['gridcell']
        grid_size = 1

    # Calculate weighted average elevation
    weighted_avg_elv = np.sum(fracarea * elevations)
    
    # TOPO2: Weighted average of topounits elevation in a gridcell
    if 'gridcell' in new_ds.sizes:  # Changed from new_ds.dims to new_ds.sizes
        topo2_data = np.full((grid_size,), weighted_avg_elv)  # 1D for gridcell
    else:
        topo2_data = np.full((lat_size, lon_size), weighted_avg_elv)  # 2D for lsmlat/lsmlon
    new_ds['TOPO2'] = xr.DataArray(
        topo2_data, 
        dims=grid_dims,
        attrs={'descriptions': 'Weighted average of topounits elevation in a gridcell'}
    )

    # topoPerGrid: Number of topounit for each grid  
    if 'gridcell' in new_ds.sizes:  # Changed from new_ds.dims to new_ds.sizes
        topopergrid_data = np.full((grid_size,), num_topounits, dtype=int)  # 1D for gridcell
    else:
        topopergrid_data = np.full((lat_size, lon_size), num_topounits, dtype=int)  # 2D for lsmlat/lsmlon
    new_ds['topoPerGrid'] = xr.DataArray(
        topopergrid_data,
        dims=grid_dims, 
        attrs={'descriptions': 'Number of topounit for each grid'}
    )

    # MaxTopounitElv: Maximum topounits elevation in a gridcell
    max_elv = np.max(elevations)
    if 'gridcell' in new_ds.sizes:  # Changed from new_ds.dims to new_ds.sizes
        maxelv_data = np.full((grid_size,), max_elv)  # 1D for gridcell
    else:
        maxelv_data = np.full((lat_size, lon_size), max_elv)  # 2D for lsmlat/lsmlon
    new_ds['MaxTopounitElv'] = xr.DataArray(
        maxelv_data,
        dims=grid_dims,
        attrs={'descriptions': 'Maximum topounits elevation in a gridcell'}
    )

    # TopounitFracArea: Fractional area of topounits
    if 'gridcell' in new_ds.sizes:  # Changed from new_ds.dims to new_ds.sizes
        fracarea_dims = ['topounit', 'gridcell'] 
        fracarea_shape = (num_topounits, grid_size)
    else:
        fracarea_dims = ['topounit', 'lsmlat', 'lsmlon'] 
        fracarea_shape = (num_topounits, lat_size, lon_size)

    # Broadcast fracarea to the correct shape
    fracarea_data = np.broadcast_to(fracarea.reshape(-1, *([1] * (len(fracarea_shape) - 1))), fracarea_shape)
    new_ds['TopounitFracArea'] = xr.DataArray(
        fracarea_data,
        dims=fracarea_dims,
        attrs={
            '_FillValue': -999.0,
            'descriptions': 'Fractional area of the subgrid of the land fraction of grid'
        }
    )

    # TopounitAveElv: Average elevation of each topounit
    if 'gridcell' in new_ds.sizes:  # Changed from new_ds.dims to new_ds.sizes
        elv_dims = ['topounit', 'gridcell'] 
        elv_shape = (num_topounits, grid_size)
    else:
        elv_dims = ['topounit', 'lsmlat', 'lsmlon']
        elv_shape = (num_topounits, lat_size, lon_size)

    # Broadcast elevations to the correct shape
    elv_data = np.broadcast_to(elevations.reshape(-1, *([1] * (len(elv_shape) - 1))), elv_shape)
    new_ds['TopounitAveElv'] = xr.DataArray(
        elv_data,
        dims=elv_dims,
        attrs={
            '_FillValue': -999.0,
            'descriptions': 'Average elevation of subgrid',
            'units': 'meters asl'
        }
    )
    
    # TopounitLateralDist: Lateral distance for each topounit (meters)
    dist_shape = elv_shape
    dist_dims = elv_dims
    dist_data = np.broadcast_to(distances.reshape(-1, *([1] * (len(dist_shape) - 1))), dist_shape)
    new_ds['TopounitLateralDist'] = xr.DataArray(
        dist_data,
        dims=dist_dims,
        attrs={
            '_FillValue': -999.0,
            'descriptions': 'Lateral distance for each topounit within gridcell',
            'units': 'meters'
        }
    )

    is_bog_data = np.broadcast_to(is_bog.reshape(-1, *([1] * (len(dist_shape) - 1))), dist_shape)
    new_ds['TopounitIsBog'] = xr.DataArray(
        is_bog_data,
        dims=dist_dims,
        attrs={
            'long_name': 'topounit bog flag',
            'units': '1',
            'flag_values': np.array([0, 1], dtype=np.int32),
            'flag_meanings': 'false true'
        }
    )

    peat_depth_data = np.broadcast_to(peat_depth.reshape(-1, *([1] * (len(dist_shape) - 1))), dist_shape)
    new_ds['TopounitPeatDepth'] = xr.DataArray(
        peat_depth_data,
        dims=dist_dims,
        attrs={
            '_FillValue': -999.0,
            'long_name': 'topounit peat depth',
            'units': 'm'
        }
    )

    till_ksat_data = np.broadcast_to(till_ksat.reshape(-1, *([1] * (len(dist_shape) - 1))), dist_shape)
    new_ds['TopounitTillKsat'] = xr.DataArray(
        till_ksat_data,
        dims=dist_dims,
        attrs={
            '_FillValue': -999.0,
            'long_name': 'restrictive till saturated hydraulic conductivity below topounit peat',
            'units': 'mm s-1'
        }
    )

    drainage_outlet_depth_data = np.broadcast_to(
        drainage_outlet_depth.reshape(-1, *([1] * (len(dist_shape) - 1))), dist_shape)
    new_ds['TopounitDrainageOutletDepth'] = xr.DataArray(
        drainage_outlet_depth_data,
        dims=dist_dims,
        attrs={
            '_FillValue': -999.0,
            'long_name': 'shared peatland drainage outlet depth below the hollow surface',
            'units': 'm'
        }
    )

    acrotelm_depth_data = np.broadcast_to(
        acrotelm_depth.reshape(-1, *([1] * (len(dist_shape) - 1))), dist_shape)
    new_ds['TopounitAcrotelmDepth'] = xr.DataArray(
        acrotelm_depth_data,
        dims=dist_dims,
        attrs={
            '_FillValue': -999.0,
            'long_name': 'prescribed acrotelm depth below the local topounit surface',
            'units': 'm',
            'comment': 'zero selects the prognostic water-table-derived boundary'
        }
    )

    # Optional surface-structure shading defaults. These variables are always
    # present on OLMT-generated topounit surfaces so the [surface_data] config
    # section can set individual topounits without special-case site code.
    new_ds['TopounitStructureShadeFrac'] = xr.DataArray(
        np.zeros(dist_shape, dtype=float),
        dims=dist_dims,
        attrs={
            '_FillValue': -999.0,
            'long_name': 'fraction of topounit covered by a surface shading structure',
            'units': '1'
        }
    )
    new_ds['TopounitStructureLightTrans'] = xr.DataArray(
        np.ones(dist_shape, dtype=float),
        dims=dist_dims,
        attrs={
            '_FillValue': -999.0,
            'long_name': 'shortwave transmissivity of topounit surface shading structure',
            'units': '1'
        }
    )
    new_ds['TopounitStructureSnowRetention'] = xr.DataArray(
        np.ones(dist_shape, dtype=float),
        dims=dist_dims,
        attrs={
            '_FillValue': -999.0,
            'long_name': 'fraction of incident snowfall retained on the topounit',
            'units': '1',
            'comment': 'rainfall is unaffected; removed snow is shed outside the represented area'
        }
    )
    
    # Copy attributes
    new_ds.attrs = dict(ds.attrs)
    if num_topounits == 3 and np.array_equal(is_bog, np.array([0, 1, 1])):
        new_ds.attrs['topounit_order'] = '1=boardwalk_fen_bareground, 2=bog_hollow, 3=bog_hummock'
        new_ds.attrs['topounit_is_bog'] = 'boardwalk_fen=0, bog_hollow=1, bog_hummock=1'
        new_ds.attrs['topounit_peat_depth_m'] = (
            f'boardwalk_fen={float(peat_depth[0]):.2f}, '
            f'bog_hollow={float(peat_depth[1]):.2f}, '
            f'bog_hummock={float(peat_depth[2]):.2f}'
        )
        new_ds.attrs['topounit_till_ksat_mm_per_day'] = 'boardwalk_fen=0.0, bog_hollow=0.1, bog_hummock=0.1'
        new_ds.attrs['topounit_acrotelm_depth_m'] = (
            f'boardwalk_fen={float(acrotelm_depth[0]):.2f}, '
            f'bog_hollow={float(acrotelm_depth[1]):.2f}, '
            f'bog_hummock={float(acrotelm_depth[2]):.2f}'
        )
    # Close old dataset and replace with new one
    ds.close()
    return new_ds
