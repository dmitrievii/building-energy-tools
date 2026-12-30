"""Offline official Atlas acquisition; never publishes unqualified data."""
import hashlib
import json
import os
from pathlib import Path
import zipfile
import tempfile
import shutil
import cdsapi
import netCDF4

ROOT = "https://cds.climate.copernicus.eu/api"
DATASET = "multi-origin-c3s-atlas"
experiment = os.environ["ATLAS_EXPERIMENT"]
if experiment not in {"historical", "ssp1_2_6", "ssp2_4_5", "ssp3_7_0", "ssp5_8_5"}:
    raise SystemExit("INVALID_EXPERIMENT")
request = {
    "origin": "cmip6", "experiment": experiment, "domain": "global",
    "period": "1850-2014" if experiment == "historical" else "2015-2100",
    "variable": "monthly_temperature", "bias_adjustment": "no_bias_adjustment",
}
out = Path("atlas-acquisition")
out.mkdir(exist_ok=True)
target = out / "original.download"
client = cdsapi.Client(url=ROOT, key=os.environ["CDS_API_TOKEN"], quiet=True, debug=False)
client.retrieve(DATASET, request, str(target))
def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()
def inspect(path):
    with netCDF4.Dataset(path) as ds:
        return {"dimensions": {k: len(v) for k,v in ds.dimensions.items()},
                "attributes": {k: str(ds.getncattr(k)) for k in ds.ncattrs()},
                "variables": {k: {"dimensions": list(v.dimensions), "dtype": str(v.dtype),
                                  "attributes": {a: str(v.getncattr(a)) for a in v.ncattrs()}}
                              for k,v in ds.variables.items()}}
receipt = {"dataset": DATASET, "doi": "10.24381/cds.h35hb680", "license": "CC-BY-4.0",
           "request": request, "bytes": target.stat().st_size, "sha256": digest(target), "members": []}
if zipfile.is_zipfile(target):
    with zipfile.ZipFile(target) as z, tempfile.TemporaryDirectory() as tmp:
        for info in z.infolist():
            if info.is_dir():
                continue
            entry = {"name": info.filename, "bytes": info.file_size, "crc32": info.CRC}
            if info.filename.lower().endswith((".nc", ".nc4", ".netcdf")):
                p = Path(tmp) / "member.nc"
                with z.open(info) as src, p.open("wb") as dst:
                    shutil.copyfileobj(src, dst)
                entry["sha256"] = digest(p)
                entry["netcdf"] = inspect(p)
                p.unlink()
            receipt["members"].append(entry)
else:
    receipt["members"].append({"name": "original.download", "sha256": receipt["sha256"], "netcdf": inspect(target)})
if not any("netcdf" in m for m in receipt["members"]):
    raise SystemExit("NO_NETCDF_MEMBERS")
(out / "receipt.json").write_text(json.dumps(receipt, indent=2, sort_keys=True))
print("ATLAS_ACQUIRED", experiment, receipt["bytes"], receipt["sha256"])
for m in receipt["members"]:
    if "netcdf" in m:
        print("NETCDF_SCHEMA", json.dumps(m, sort_keys=True))
