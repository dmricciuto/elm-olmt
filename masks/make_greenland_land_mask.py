#!/usr/bin/env python3
"""Create a 0.5-degree Greenland landmass mask for OLMT regional runs."""

import argparse
from pathlib import Path

import cartopy.io.shapereader as shpreader
import numpy as np
import xarray as xr
from shapely.geometry import Polygon
from shapely.ops import unary_union
from shapely.prepared import prep


def normalize_lon(values):
    values = np.asarray(values, dtype=float).copy()
    values[values > 180.0] -= 360.0
    return values


def greenland_geometry(admin1_shapefile):
    records = shpreader.Reader(str(admin1_shapefile)).records()
    geometries = []
    for record in records:
        attrs = record.attributes
        if attrs.get("admin") == "Greenland" or attrs.get("geonunit") == "Greenland":
            geometries.append(record.geometry)
    if not geometries:
        raise ValueError("No Greenland admin polygons found in "+str(admin1_shapefile))
    return unary_union(geometries)


def cell_polygon(xcorners, ycorners):
    xcorners = normalize_lon(xcorners)
    return Polygon(list(zip(xcorners, ycorners))).buffer(0)


def make_mask(domain_file, admin1_shapefile):
    with xr.open_dataset(domain_file, decode_times=False) as ds:
        lat = ds["yc"].load()
        lon = xr.DataArray(normalize_lon(ds["xc"].values), dims=ds["xc"].dims, attrs=ds["xc"].attrs)
        xv = ds["xv"].load()
        yv = ds["yv"].load()
        native_mask = ds["mask"].load().values > 0
        frac = ds["frac"].load()

    greenland = greenland_geometry(admin1_shapefile)
    greenland_prepared = prep(greenland)
    minx, miny, maxx, maxy = greenland.bounds
    candidate = (
        native_mask
        & (lat.values >= miny - 1.0)
        & (lat.values <= maxy + 1.0)
        & (lon.values >= minx - 1.0)
        & (lon.values <= maxx + 1.0)
    )

    mask = np.zeros(lat.shape, dtype=np.int32)
    for j, i in zip(*np.where(candidate)):
        poly = cell_polygon(xv.values[j, i, :], yv.values[j, i, :])
        if not poly.is_empty and greenland_prepared.intersects(poly):
            mask[j, i] = 1

    out = xr.Dataset(
        data_vars={
            "LATIXY": lat.rename({"nj": "lsmlat", "ni": "lsmlon"}),
            "LONGXY": lon.rename({"nj": "lsmlat", "ni": "lsmlon"}),
            "GREENLAND_LAND_MASK": xr.DataArray(
                mask,
                dims=("lsmlat", "lsmlon"),
                attrs={
                    "long_name": "Greenland landmass mask",
                    "description": (
                        "1 where the 0.5-degree domain cell intersects Natural Earth "
                        "Greenland admin-1 land polygons and the native ELM domain mask is active"
                    ),
                    "source_domain": str(domain_file),
                    "source_polygon": str(admin1_shapefile),
                },
            ),
            "native_domain_frac": frac.rename({"nj": "lsmlat", "ni": "lsmlon"}),
        },
        attrs={
            "title": "Greenland landmass mask for OLMT 0.5-degree regional simulations",
            "active_cell_count": int(np.count_nonzero(mask)),
        },
    )
    out["LATIXY"].attrs.update({"long_name": "latitude", "units": "degrees north"})
    out["LONGXY"].attrs.update({"long_name": "longitude", "units": "degrees east"})
    out["native_domain_frac"].attrs.update({"long_name": "native ELM domain land fraction"})
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--domain",
        default="../inputdata/share/domains/domain.clm/domain.lnd.360x720_cruncep.c20190221.nc",
        help="Global 0.5-degree ELM domain file",
    )
    parser.add_argument(
        "--admin1",
        default=str(
            Path.home()
            / ".local/share/cartopy/shapefiles/natural_earth/cultural/"
            / "ne_10m_admin_1_states_provinces_lakes.shp"
        ),
        help="Natural Earth admin-1 shapefile containing Greenland polygons",
    )
    parser.add_argument(
        "--output",
        default="data/greenland/greenland_land_mask_0.5x0.5.nc",
        help="Output NetCDF mask file",
    )
    args = parser.parse_args()

    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    mask = make_mask(Path(args.domain), Path(args.admin1))
    tmp = output.with_suffix(output.suffix + ".tmp")
    mask.to_netcdf(tmp)
    tmp.replace(output)
    print("Wrote", output)
    print("Active Greenland cells:", int(mask.attrs["active_cell_count"]))


if __name__ == "__main__":
    main()
