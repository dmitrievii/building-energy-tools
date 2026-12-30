"""Reduce pinned official Atlas v2.0 originals to per-member monthly climatologies."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import zipfile
import netCDF4 as nc
import numpy as np

PINS = {
    "historical": "159a804883767567717ed80471406056a337995efe4ab1e677f3ab741d2c9a76",
    "ssp1_2_6": "a41b8bcddbdd39ed4d092c0f3a4a747eef70a66b4916b26bc53e7d92db883c66",
    "ssp2_4_5": "5a4f2ee44e5981c4d4ab05f37960d80dab19963871dc5ea0d5bb508b1743d3c6",
    "ssp3_7_0": "f7ddf19bdc676e006204694a2d8d123f4a08f742f4d012f77eed92254530ff52",
    "ssp5_8_5": "5ac71c5d088a8ffab9f1892748a268eb47c5296cdc4d5f145899b611da0a1ca5",
}
def require(condition, reason):
    if not condition:
        raise ValueError(reason)
def sha(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()
def main():
    exp = os.environ["ATLAS_EXPERIMENT"]
    source = Path("atlas-acquisition")
    out = Path("atlas-reduced")
    out.mkdir(exist_ok=True)
    receipt = json.loads((source/"receipt.json").read_text())
    original = source/"original.download"
    require(sha(original)==receipt["sha256"], "ARCHIVE_HASH")
    require(receipt["request"]["experiment"]==exp, "REQUEST_EXPERIMENT")
    entries = [x for x in receipt["members"] if "netcdf" in x]
    require(len(entries)==1 and entries[0]["sha256"]==PINS[exp], "PINNED_SOURCE")
    p = source/"working.nc"
    with zipfile.ZipFile(original) as z, z.open(entries[0]["name"]) as src, p.open("wb") as dst:
        shutil.copyfileobj(src,dst)
    require(sha(p)==PINS[exp], "NETCDF_HASH")
    original.unlink()
    windows = [(1995,2014)] if exp=="historical" else [(2021,2040),(2041,2060),(2081,2100)]
    with nc.Dataset(p) as ds:
        require(ds.source=="CMIP6" and ds.product_version=="v2.0" and ds.experiment_id==exp.replace("_",""), "SOURCE_ID")
        v=ds["t"]
        require(v.dimensions==("member","time","lat","lon") and v.units=="degC" and v.standard_name=="air_temperature", "VARIABLE_CONTRACT")
        lat=np.asarray(ds["lat"][:],float); lon=(np.asarray(ds["lon"][:],float)+180)%360-180
        iy=np.argsort(lat); ix=np.argsort(lon)
        lat=lat[iy]; lon=lon[ix]
        require(np.allclose(lat,np.arange(-89.5,90,1),rtol=0,atol=1e-8) and np.allclose(lon,np.arange(-179.5,180,1),rtol=0,atol=1e-8),"GRID")
        ids=[str(x) for x in ds["member_id"][:]]
        models=[str(x) for x in ds["gcm_model"][:]]
        variants=[str(x) for x in ds["gcm_variant"][:]]
        institutions=[str(x) for x in ds["gcm_institution"][:]]
        require(len(set(ids))==len(ids) and all(ids),"MEMBER_ID")
        tv=ds["time"]; dates=nc.num2date(tv[:],tv.units,tv.calendar)
        ym=[(d.year,d.month) for d in dates]
        start,end=(1850,2014) if exp=="historical" else (2015,2100)
        require(ym==[(y,m) for y in range(start,end+1) for m in range(1,13)],"TIME_CENSUS")
        for a,b in windows:
            indices=[i for i,(y,m) in enumerate(ym) if a<=y<=b]
            require(len(indices)==240,"WINDOW")
            values=np.empty((len(ids),12,180,360),dtype=np.float64)
            for k in range(len(ids)):
                for m in range(12):
                    raw=np.ma.asarray(v[k,indices[m::12],:,:],dtype=np.float64).filled(np.nan)
                    require(not np.isinf(raw).any() and not np.any(np.isfinite(raw)&((raw < -100)|(raw > 80))),"PHYSICAL_RANGE")
                    values[k,m]=raw.mean(axis=0)[iy][:,ix]
            path=out/f"{a}-{b}.npz"
            np.savez_compressed(path,lat=lat,lon=lon,values=values,member_id=np.array(ids),model=np.array(models),variant=np.array(variants),institution=np.array(institutions))
            print("CLIMATOLOGY",exp,a,b,sha(path), "complete_member_cells",int(np.isfinite(values).all(axis=1).sum()),flush=True)
        meta={"experiment":exp,"source_sha256":PINS[exp],"archive_sha256":receipt["sha256"],"version":"v2.0","members":[dict(id=i,model=m,variant=v,institution=n) for i,m,v,n in zip(ids,models,variants,institutions)],"windows":windows,"operator":"equal-year monthly mean; all 20 years required","outputs":{p.name:sha(p) for p in out.glob("*.npz")}}
        (out/"receipt.json").write_text(json.dumps(meta,indent=2,sort_keys=True))
        print("MEMBER_INVENTORY",json.dumps(meta),flush=True)
    p.unlink()
if __name__=="__main__":
    main()
