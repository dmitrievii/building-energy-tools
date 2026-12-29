"""Offline, lossless F1-equivalent annual spatial tiles (research only).

The trusted input is an independently retained SHA-256 manifest and NASA
catalogue, not a filename alone. A tile receipt must be pinned by its consumer.
Float64 stores exactly the decoded physical operands used by F1; original
NetCDF bytes remain separate evidence. No network or production fallback.
"""
from __future__ import annotations

from contextlib import contextmanager
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import tempfile
import zipfile

import numpy as np

from . import f26_tiles as ops
from .f1_sources import (ROOT, SPECS, SCENARIOS, SignalRequest, MAX_PACKET,
                         admit_nex_packet, catalog_path, catalog_url, subset_url,
                         decode_point, _noleap_serial, _text)
from .model_sources import bounded_zip

SCHEMA = "IGE_F26A_ANNUAL_RAW_TILE_v1"
MAX_SIDE = 32
MAX_BYTES = 365 * MAX_SIDE**2 * len(SPECS) * 8 + 1024**2
MODEL, MEMBER, VERSION = "CanESM5", "r1i1p1f1", "v2.0"


def digest(path):
    with open(path, "rb") as f:
        return sha256_file(f)


def sha256_file(f):
    h = sha256()
    for chunk in iter(lambda: f.read(1024**2), b""):
        h.update(chunk)
    return h.hexdigest()


def json_bytes(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def identity(scenario, year):
    if (type(year) is not int or not 1950 <= year <= 2100 or
            (scenario != "historical" if year <= 2014 else scenario not in SCENARIOS)):
        raise ValueError("F26_YEAR_SCENARIO")
    return dict(model=MODEL, member=MEMBER, version=VERSION, scenario=scenario,
                year=year, calendar="noleap", daily_label="12:00 UTC")


def grid_axis(values, *, latitude):
    a = np.asarray(values, dtype=np.float64)
    lo, hi = (-59.875, 89.875) if latitude else (-179.875, 179.875)
    if (a.ndim != 1 or not 1 <= len(a) <= MAX_SIDE or not np.isfinite(a).all()
            or np.any(a < lo) or np.any(a > hi)
            or not np.array_equal(a, np.round((a-.125)*4)/4+.125)
            or not np.all(np.diff(a) == .25)):
        raise ValueError("F26_GRID_AXIS")
    return a


def source_path(scenario, year, var):
    return (f"AMES/NEX/GDDP-CMIP6/{MODEL}/{scenario}/{MEMBER}/{var}/"
            f"{var}_day_{MODEL}_{scenario}_{MEMBER}_gn_{year}_{VERSION}.nc")


def valid_hash(value):
    return isinstance(value, str) and re.fullmatch(r"[0-9a-f]{64}", value) is not None


def validate_sources(sources, scenario, year):
    if set(sources) != set(SPECS):
        raise ValueError("F26_SOURCE_CENSUS")
    for var, record in sources.items():
        path = source_path(scenario, year, var)
        if (record.get("catalog_path") != path or
                record.get("catalog_url") != f"{ROOT}/catalog/{path.rsplit('/',1)[0]}/catalog.xml"
                or not valid_hash(record.get("catalog_sha256"))
                or not valid_hash(record.get("sha256"))
                or type(record.get("bytes")) is not int or record["bytes"] <= 0):
            raise ValueError("F26_SOURCE_PROVENANCE")
        kind = record.get("kind")
        if kind == "original_netcdf":
            if record.get("url") != f"{ROOT}/fileServer/{path}":
                raise ValueError("F26_SOURCE_URL")
        elif kind == "retained_ncss":
            if not valid_hash(record.get("packet_sha256")):
                raise ValueError("F26_PACKET_PROVENANCE")
            req = SignalRequest(**{**record["request"],
                "reference_window": tuple(record["request"]["reference_window"]),
                "future_window": tuple(record["request"]["future_window"])})
            if (scenario, year, var) not in req.jobs or record.get("url") != subset_url(req, path, year, var):
                raise ValueError("F26_POINT_PROVENANCE")
        else:
            raise ValueError("F26_SOURCE_KIND")
    if len({r["kind"] for r in sources.values()}) != 1:
        raise ValueError("F26_MIXED_TRANSPORT")


def validate_tile(meta, arrays):
    scenario, year = meta["identity"]["scenario"], meta["identity"]["year"]
    if meta["schema"] != SCHEMA or meta["identity"] != identity(scenario, year):
        raise ValueError("F26_IDENTITY")
    lat = grid_axis(meta["latitude"], latitude=True)
    lon = grid_axis(meta["longitude"], latitude=False)
    validate_sources(meta["sources"], scenario, year)
    if set(arrays) != set(SPECS):
        raise ValueError("F26_VARIABLE_CENSUS")
    shape = (365, len(lat), len(lon))
    if any(v.shape != shape or v.dtype != np.dtype("<f8") for v in arrays.values()):
        raise ValueError("F26_TILE_SHAPE_OR_DTYPE")
    if meta["units"] != {v: SPECS[v][0] for v in SPECS}:
        raise ValueError("F26_UNITS")
    if meta["array_sha256"] != {v: sha256(a.tobytes(order="C")).hexdigest() for v,a in arrays.items()}:
        raise ValueError("F26_ARRAY_HASH")
    if next(iter(meta["sources"].values()))["kind"] == "retained_ncss":
        requests = [r["request"] for r in meta["sources"].values()]
        if (shape != (365,1,1) or any(r != requests[0] for r in requests)
                or len({r["packet_sha256"] for r in meta["sources"].values()}) != 1
                or abs(lat[0]-requests[0]["latitude"]) > .125001
                or abs((lon[0]-requests[0]["longitude"]+180)%360-180) > .125001):
            raise ValueError("F26_POINT_GRID")
    return ops.build_annual_tile(arrays)


def write_tile(directory, scenario, year, latitudes, longitudes, values, sources):
    """Atomic content-addressed publication; returns a portable receipt."""
    lat = grid_axis(latitudes, latitude=True)
    lon = grid_axis(longitudes, latitude=False)
    arrays = {k: np.ascontiguousarray(v, dtype="<f8") for k,v in values.items()}
    meta = dict(schema=SCHEMA, identity=identity(scenario, year),
                latitude=lat.tolist(), longitude=lon.tolist(), sources=sources,
                units={v:SPECS[v][0] for v in SPECS},
                array_sha256={k:sha256(v.tobytes()).hexdigest() for k,v in arrays.items()})
    validate_tile(meta, arrays)
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(suffix=".npz", dir=directory)
    try:
        with os.fdopen(fd, "wb") as f:
            np.savez_compressed(f, manifest=np.frombuffer(json_bytes(meta), dtype=np.uint8), **arrays)
            f.flush()
            os.fsync(f.fileno())
        checksum = digest(tmp)
        name = checksum + ".npz"
        os.replace(tmp, directory/name)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)
    return dict(file=name, sha256=checksum, bytes=(directory/name).stat().st_size,
                identity=meta["identity"], latitude=meta["latitude"], longitude=meta["longitude"])


def read_tile(directory, receipt):
    checksum = receipt["sha256"]
    if not valid_hash(checksum) or receipt["file"] != checksum+".npz":
        raise ValueError("F26_TILE_RECEIPT")
    path = Path(directory)/receipt["file"]
    with path.open("rb") as f:
        size = os.fstat(f.fileno()).st_size
        if size != receipt["bytes"] or size > MAX_BYTES or sha256_file(f) != checksum:
            raise ValueError("F26_TILE_HASH_OR_SIZE")
        f.seek(0)
        with zipfile.ZipFile(f) as z:
            infos = z.infolist()
            if (len(infos) != len(SPECS)+1 or
                    {i.filename for i in infos} != {k+".npy" for k in (*SPECS,"manifest")}
                    or sum(i.file_size for i in infos) > MAX_BYTES
                    or z.getinfo("manifest.npy").file_size > 256*1024):
                raise ValueError("F26_ARCHIVE_CENSUS")
        f.seek(0)
        with np.load(f, allow_pickle=False) as z:
            meta = json.loads(z["manifest"].tobytes())
            arrays = {k:z[k] for k in SPECS}
    for key in ("identity","latitude","longitude"):
        if meta[key] != receipt[key]:
            raise ValueError("F26_RECEIPT_IDENTITY")
    validate_tile(meta, arrays)
    return meta, arrays


def request_grid(request):
    lat, lon = request.latitude, (request.longitude+180)%360-180
    if abs(lat*4-round(lat*4)) < 1e-5 or abs(lon*4-round(lon*4)) < 1e-5:
        raise ValueError("F26_AMBIGUOUS_GRID_BOUNDARY")
    return np.floor(lat*4)/4+.125, np.floor(lon*4)/4+.125


def query(directory, receipts, request):
    """Resolve each required year at the unique nearest cell; no partial periods."""
    lat, lon = request_grid(request)
    jobs = list(dict.fromkeys((s,y) for s,y,_ in request.jobs))
    historical, future, used, source_packets = [], [], [], set()
    for scenario, year in jobs:
        matches = [r for r in receipts if r["identity"] == identity(scenario, year)
                   and lat in r["latitude"] and lon in r["longitude"]]
        if len(matches) != 1:
            raise ValueError("F26_MISSING_OR_AMBIGUOUS_ANNUAL_TILE")
        r = matches[0]
        meta, raw = read_tile(directory, r)
        i,j = meta["latitude"].index(lat), meta["longitude"].index(lon)
        # Extract only the required point before reducing, preserving F1 order.
        point = ops.build_annual_tile({k:v[:,i:i+1,j:j+1] for k,v in raw.items()})
        (historical if year <= request.reference_window[1] else future).append(point)
        used.append(r["sha256"])
        source_packets.update(v.get("packet_sha256") for v in meta["sources"].values())
    evidence = dict(
        schema=SCHEMA, grid=[float(lat),float(lon)], request=request.to_dict(),
        annual_tile_sha256=used, original_source_semantics="F1_CANESM5_V2",
        daily_time_bounds_verified=False, production_ready=False)
    if len(source_packets) == 1 and None not in source_packets:
        evidence["source_packet_sha256"] = next(iter(source_packets))
    return ops.period_signals(historical, future, 0, 0), evidence


def import_point_packet(directory, packet, expected_sha, request):
    """Convert the exact admitted NCSS packet into one-cell annual tiles."""
    baseline, evidence = admit_nex_packet(packet, expected_sha, request)
    files = bounded_zip(packet, byte_limit=MAX_PACKET, member_limit=640)
    manifest = json.loads(files["manifest.json"])
    by_name = {r["file"]:r for r in manifest["receipts"]}
    annual = {}
    for scenario, year, var in request.jobs:
        name, cat = f"{scenario}_{year}_{var}.nc", f"catalog_{scenario}_{var}.xml"
        data, _, proof = decode_point(files[name], var, year, request)
        values, sources = annual.setdefault((scenario,year), ({},{}))
        values[var] = data.reshape(365,1,1)
        sources[var] = dict(kind="retained_ncss", request=request.to_dict(), packet_sha256=expected_sha,
            sha256=by_name[name]["sha256"], bytes=by_name[name]["bytes"], url=by_name[name]["url"],
            catalog_path=catalog_path(files[cat], request, scenario, year, var),
            catalog_url=by_name[cat]["url"], catalog_sha256=by_name[cat]["sha256"])
    lat,lon = evidence["grid"]
    receipts = [write_tile(directory,s,y,[lat],[lon],v,p) for (s,y),(v,p) in annual.items()]
    return receipts, baseline, evidence


@contextmanager
def open_netcdf(path):
    """Classic CDF via SciPy, NetCDF4/HDF5 via optional offline dependency."""
    with open(path,"rb") as f:
        magic = f.read(8)
    if magic.startswith((b"CDF\x01", b"CDF\x02")):
        from scipy.io import netcdf_file
        with netcdf_file(path, "r", mmap=True) as ds:
            yield ds
    else:
        try:
            from netCDF4 import Dataset
        except ImportError as e:
            raise RuntimeError("F26_INSTALL_OFFLINE_NETCDF4") from e
        with Dataset(path, "r") as ds:
            ds.set_auto_maskandscale(False)
            yield ds


def attr(var, name, default=""):
    return getattr(var,name,default)


def extract(path, var, year, latitudes, longitudes, scenario=None):
    """Read bounded hyperslabs; reject incorrect coordinates, time, units or missing values."""
    with open_netcdf(path) as ds:
        for key, expected in (("source_id", MODEL), ("variant_label", MEMBER), ("experiment_id", scenario)):
            if expected is not None and hasattr(ds,key) and _text(getattr(ds,key)) != expected:
                raise ValueError("F26_NETCDF_SOURCE_IDENTITY")
        return _extract_dataset(ds,var,year,latitudes,longitudes)


def _extract_dataset(ds,var,year,latitudes,longitudes):
    f,t,la,lo = (ds.variables[k] for k in (var,"time","lat","lon"))
    if (tuple(f.dimensions) != ("time","lat","lon") or tuple(t.dimensions) != ("time",)
            or tuple(la.dimensions) != ("lat",) or tuple(lo.dimensions) != ("lon",)
            or f.shape != (365,len(la[:]),len(lo[:]))):
        raise ValueError("F26_NETCDF_DIMENSIONS")
    if (_text(attr(la,"units")) not in ("degrees_north","degree_north")
            or _text(attr(lo,"units")) not in ("degrees_east","degree_east")):
        raise ValueError("F26_COORDINATE_UNITS")
    if _text(attr(t,"calendar")) not in ("noleap","365_day"):
        raise ValueError("F26_CALENDAR")
    m = re.fullmatch(r"[Dd]ays? since (\d{4})-(\d{2})-(\d{2})(?:T00:00:00Z| 00:00:00)?", _text(attr(t,"units")))
    if not m:
        raise ValueError("F26_CF_TIME_UNITS")
    o,month,day = map(int,m.groups())
    if not 1 <= month <= 12 or not 1 <= day <= (31,28,31,30,31,30,31,31,30,31,30,31)[month-1]:
        raise ValueError("F26_CF_ORIGIN")
    axis = np.array(t[:], dtype=float, copy=True)
    if axis.shape != (365,) or not np.allclose(axis,np.arange(365)+_noleap_serial(year)-_noleap_serial(o,month,day)+.5,rtol=0,atol=1e-8):
        raise ValueError("F26_DAILY_CENSUS")
    units = {SPECS[var][0]} | ({"kg kg-1","kg/kg"} if var == "huss" else set())
    if _text(attr(f,"units")) not in units:
        raise ValueError("F26_SOURCE_UNITS")
    a,b = np.array(la[:],dtype=float,copy=True), np.array(lo[:],dtype=float,copy=True)
    b = (b+180)%360-180
    def indices(axis, wanted):
        if (not np.isfinite(axis).all() or len(np.unique(axis)) != len(axis)
                or not np.array_equal(axis,np.round((axis-.125)*4)/4+.125)):
            raise ValueError("F26_SOURCE_GRID")
        ix = [np.flatnonzero(axis == v) for v in wanted]
        if any(len(i)!=1 for i in ix):
            raise ValueError("F26_GRID_NOT_COVERED")
        return [int(i[0]) for i in ix]
    ii,jj = indices(a,latitudes),indices(b,longitudes)
    # Read consecutive latitude/longitude ranges; reject non-local source layout.
    if max(ii)-min(ii)+1 != len(ii) or max(jj)-min(jj)+1 != len(jj):
        raise ValueError("F26_NONCONTIGUOUS_HYPERSLAB")
    slab = np.array(f[:,min(ii):max(ii)+1,min(jj):max(jj)+1],dtype=float,copy=True)
    slab = slab[:,np.array(ii)-min(ii),:][:,:,np.array(jj)-min(jj)]
    for key in ("_FillValue","missing_value"):
        if hasattr(f,key):
            for fill in np.atleast_1d(getattr(f,key)):
                slab[slab == fill] = np.nan
    return slab*float(attr(f,"scale_factor",1.))+float(attr(f,"add_offset",0.))

def ingest_netcdf(directory, source_directory, manifest, scenario, year, latitudes, longitudes):
    """Manifest keys are the nine variables, with pinned source and catalogue hashes.
    Source files must be named exactly as the catalogue's versioned annual object.
    """
    identity(scenario,year)
    lat,lon = grid_axis(latitudes,latitude=True),grid_axis(longitudes,latitude=False)
    if set(manifest) != set(SPECS):
        raise ValueError("F26_SOURCE_CENSUS")
    req = SignalRequest(float(lat[0]),float(lon[0]),scenario=scenario if scenario != "historical" else "ssp245")
    root = Path(source_directory)
    values,sources = {},{}
    for var in SPECS:
        row = manifest[var]
        cat = root/f"catalog_{scenario}_{var}.xml"
        if cat.stat().st_size > 2*1024**2:
            raise ValueError("F26_CATALOG_SIZE")
        raw = cat.read_bytes()
        if sha256(raw).hexdigest() != row["catalog_sha256"]:
            raise ValueError("F26_CATALOG_HASH")
        path = catalog_path(raw,req,scenario,year,var)
        nc = root/path.rsplit("/",1)[1]
        checksum = digest(nc)
        if checksum != row["sha256"]:
            raise ValueError("F26_NETCDF_HASH")
        values[var] = extract(nc,var,year,lat,lon,scenario)
        # Reject changes while reading source slices.
        if digest(nc) != checksum:
            raise ValueError("F26_SOURCE_CHANGED_DURING_READ")
        sources[var] = dict(kind="original_netcdf",sha256=checksum,bytes=nc.stat().st_size,
            catalog_sha256=row["catalog_sha256"],catalog_path=path,
            catalog_url=catalog_url(req,scenario,var),url=f"{ROOT}/fileServer/{path}")
    return write_tile(directory,scenario,year,lat,lon,values,sources)
