"""Offline loader for original Copernicus Atlas CMIP6 monthly tas NetCDF files.

Example: python scripts/ige_f27_atlas.py receipts.json /persistent/atlas
See research/ige_cmip6/f27/README.md. Never downloads or accepts synthetic
coefficients as official source data.
"""
import argparse
import hashlib
import json
from pathlib import Path
import numpy as np
from epw_climate_analyzer.engine.f27_tiles import publish, grid, SCENARIOS, PERIODS, REFERENCE, DOI


def read_original(path, expected, window, experiment, model, member):
    from netCDF4 import Dataset, num2date
    with path.open("rb") as stream:
        actual = hashlib.file_digest(stream, "sha256").hexdigest()
    if actual != expected:
        raise ValueError("F27_ORIGINAL_SOURCE_HASH_MISMATCH")
    with Dataset(path) as ds:
        # A non-CMIP6/regridded product without these identity fields needs
        # independent review, not inferred file-name metadata.
        for key, value in (("source_id",model),("variant_label",member),("experiment_id",experiment)):
            if getattr(ds,key,None) != value:
                raise ValueError("F27_ORIGINAL_IDENTITY_" + key)
        var = ds.variables["tas"]
        if var.dimensions != ("time","lat","lon") or getattr(var,"units",None) not in ("K","kelvin","degC","degree_Celsius"):
            raise ValueError("F27_ORIGINAL_TAS_DIMENSIONS_OR_UNITS")
        if "time: mean" not in getattr(var,"cell_methods",""):
            raise ValueError("F27_ORIGINAL_MONTHLY_MEAN_NOT_DOCUMENTED")
        lat = np.asarray(ds.variables["lat"][:],float)
        lon = (np.asarray(ds.variables["lon"][:],float)+180)%360-180
        iy, ix = np.argsort(lat), np.argsort(lon)
        lat,lon=grid(lat[iy],lon[ix])
        time=ds.variables["time"]
        dates=num2date(time[:],time.units,calendar=getattr(time,"calendar","standard"))
        keys=[(d.year,d.month) for d in dates]
        if keys != sorted(set(keys)):
            raise ValueError("F27_ORIGINAL_MONTHS_REORDERED_OR_DUPLICATED")
        expected_months=[(y,m) for y in range(window[0],window[1]+1) for m in range(1,13)]
        if any(k not in keys for k in expected_months):
            raise ValueError("F27_ORIGINAL_MISSING_MONTH")
        # Require full month bounds; no partial month or time-point inference.
        bound_name=getattr(time,"bounds",None)
        if bound_name not in ds.variables:
            raise ValueError("F27_ORIGINAL_TIME_BOUNDS")
        bounds=ds.variables[bound_name]
        if bounds.shape!=(len(keys),2):
            raise ValueError("F27_ORIGINAL_TIME_BOUNDS")
        decoded=num2date(bounds[:],time.units,calendar=getattr(time,"calendar","standard"))
        sums=np.zeros((12,len(lat),len(lon))); valid=np.ones_like(sums,dtype=bool)
        for y,m in expected_months:
            idx=keys.index((y,m)); start,end=decoded[idx]
            next_month=(y+1,1) if m==12 else (y,m+1)
            if ((start.year,start.month,start.day,start.hour,start.minute,start.second)!=(y,m,1,0,0,0)
                or (end.year,end.month,end.day,end.hour,end.minute,end.second)!=(*next_month,1,0,0,0)):
                raise ValueError("F27_PARTIAL_OR_WRONG_MONTH_BOUNDS")
            a=np.ma.asarray(var[idx],dtype=float).filled(np.nan)[iy][:,ix]
            if var.units in ("K","kelvin"): a-=273.15
            good=np.isfinite(a)
            if np.any((a[good]<-100)|(a[good]>80)):
                raise ValueError("F27_ORIGINAL_TAS_DOMAIN")
            valid[m-1]&=good
            sums[m-1]+=np.where(good,a,0)
        values=np.where(valid,sums/(window[1]-window[0]+1),np.nan)
        return lat,lon,values


def build(receipts, directory):
    if receipts["doi"]!=DOI or receipts["license"]!="CC-BY-4.0" or not receipts["dataset_version"]:
        raise ValueError("F27_OFFICIAL_SOURCE_AND_LICENSE_REQUIRED")
    model,member=receipts["model"],receipts["member"]
    hist=receipts["historical"]
    lat,lon,reference=read_original(Path(hist["path"]),hist["sha256"],REFERENCE,"historical",model,member)
    result=[]
    for scenario,future in receipts["future"].items():
        if scenario not in SCENARIOS: raise ValueError("F27_SCENARIO")
        for period,window in PERIODS.items():
            a,b,signal=read_original(Path(future["path"]),future["sha256"],window,scenario,model,member)
            if not np.array_equal(a,lat) or not np.array_equal(b,lon):
                raise ValueError("F27_REFERENCE_FUTURE_GRID_MISMATCH")
            sha,manifest=publish(directory,lat,lon,signal-reference,scenario=scenario,period=period,
                provenance={"model":model,"member":member,"dataset_version":receipts["dataset_version"],
                "license":receipts["license"],"original_sha256":{"historical":hist["sha256"],scenario:future["sha256"]},
                "operator":"equal-year mean of complete monthly mean tas, future minus historical, K",
                "attribution":"Contains modified Copernicus Climate Change Service information; see DOI and source receipts."})
            result.append({"scenario":scenario,"period":period,"manifest_sha256":sha,
                           "complete_cells":manifest["complete_cells"],"grid_cells":manifest["grid_cells"]})
    return result


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("receipts",type=Path);parser.add_argument("directory",type=Path)
    args=parser.parse_args()
    print(json.dumps(build(json.loads(args.receipts.read_text()),args.directory),indent=2))
