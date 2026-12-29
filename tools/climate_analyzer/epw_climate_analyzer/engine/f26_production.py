"""F2.6B immutable, explicitly pinned persistent climate database and portable replay.

Only complete, unique exact-cell coverage is admitted. Missing coverage may use
the existing original acquisition route; invalid configured data never does.
Original NetCDFs/catalogues remain in the offline source archive, not in every
user export. Portable packets contain lossless point operands and their lineage.
"""
from __future__ import annotations

from contextlib import contextmanager, ExitStack
from hashlib import sha256
import io
import json
import os
from pathlib import Path
import tempfile
import zipfile

import numpy as np

from . import f26_database as db
from .f1_sources import SPECS, SignalRequest, catalog_path, catalog_url, ROOT
from .model_sources import bounded_zip

CATALOG = "IGE_F26B_CATALOG_v1"
PACKET = "IGE_F26B_POINT_REPLAY_v1"
SEED = Path(__file__).resolve().parents[4]/"research/ige_cmip6/f26b/graz_seed.zip"
SEED_SHA = "4269db8e0d7b16fced9e5cf24758c7ef39105b17b7b4a9d36261eb86cfe51112"
MAX_INDEX = 32*1024**2
MAX_POINT_PACKET = 8*1024**2
TILE_SOURCE = "NASA_NEX_F26B_point.sources.zip"
ORIGINAL_SOURCE = "NASA_NEX_original.sources.zip"


class CoverageMissing(ValueError):
    """No complete, unambiguous exact-cell annual census."""


def year_key(scenario, year):
    db.identity(scenario, year)
    return f"{scenario}_{year}"


def _pinned_json(path, expected, limit=MAX_INDEX):
    if not db.valid_hash(expected) or path.stat().st_size > limit:
        raise ValueError("F26B_INDEX_HASH_OR_SIZE")
    raw = path.read_bytes()
    if sha256(raw).hexdigest() != expected:
        raise ValueError("F26B_INDEX_HASH_OR_SIZE")
    return json.loads(raw)


def publish_catalog(directory, receipts):
    """Group content-addressed receipts by scenario/year, deduplicating only identical tiles.

    Overlapping distinct cells are refused, not resolved by insertion order.
    Publish a new immutable catalogue; operators pin the returned hash.
    """
    root = Path(directory)
    root.mkdir(parents=True, exist_ok=True)
    groups = {}
    for r in receipts:
        key = year_key(r["identity"]["scenario"], r["identity"]["year"])
        if r["identity"] != db.identity(r["identity"]["scenario"], r["identity"]["year"]):
            raise ValueError("F26B_INDEX_IDENTITY")
        group = groups.setdefault(key, {})
        if r["sha256"] in group and group[r["sha256"]] != r:
            raise ValueError("F26B_INDEX_CONFLICT")
        group[r["sha256"]] = r
    annual = {}
    for key, group in sorted(groups.items()):
        occupied = set()
        for r in group.values():
            lat = db.grid_axis(r["latitude"], latitude=True)
            lon = db.grid_axis(r["longitude"], latitude=False)
            cells = {(float(a),float(b)) for a in lat for b in lon}
            if occupied & cells:
                raise ValueError("F26B_OVERLAPPING_TILES_"+key)
            occupied.update(cells)
        raw = db.json_bytes({"schema": db.SCHEMA, "tiles": sorted(group.values(),key=lambda r:r["sha256"])})
        digest = sha256(raw).hexdigest()
        _publish(root/(digest+".json"),raw)
        annual[key] = {"sha256":digest,"tiles":len(group),"cells":len(occupied)}
    raw = db.json_bytes({"schema": CATALOG,"annual":annual})
    digest = sha256(raw).hexdigest()
    _publish(root/(digest+".json"),raw)
    return digest


def _publish(path, body):
    """Atomic immutable publication; no visible incomplete catalogue."""
    if path.exists():
        if path.read_bytes()!=body: raise ValueError("F26B_CONTENT_ADDRESS_CONFLICT")
        return
    fd, tmp = tempfile.mkstemp(dir=path.parent)
    try:
        with os.fdopen(fd,"wb") as f:
            f.write(body); f.flush(); os.fsync(f.fileno())
        os.replace(tmp,path)
    finally:
        if os.path.exists(tmp): os.unlink(tmp)


def select_receipts(directory, catalog_sha, request):
    root = Path(directory)
    catalog = _pinned_json(root/(str(catalog_sha)+".json"),catalog_sha,1024**2)
    if catalog.get("schema") != CATALOG: raise ValueError("F26B_CATALOG_SCHEMA")
    try:
        lat,lon = db.request_grid(request)
    except ValueError as exc:
        if str(exc)=="F26_AMBIGUOUS_GRID_BOUNDARY":
            raise CoverageMissing(str(exc)) from exc
        raise
    use=[]; missing=[]
    for scenario,year in dict.fromkeys((s,y) for s,y,_ in request.jobs):
        key=year_key(scenario,year)
        row=catalog["annual"].get(key)
        if row is None:
            missing.append(key); continue
        pin=row["sha256"]
        annual=_pinned_json(root/(str(pin)+".json"),pin)
        if annual.get("schema")!=db.SCHEMA or len(annual["tiles"])!=row["tiles"]:
            raise ValueError("F26B_ANNUAL_INDEX")
        if any(r["identity"]!=db.identity(scenario,year) for r in annual["tiles"]):
            raise ValueError("F26B_ANNUAL_IDENTITY")
        matches=[r for r in annual["tiles"] if lat in r["latitude"] and lon in r["longitude"]]
        if len(matches)>1: raise ValueError("F26B_AMBIGUOUS_TILE_"+key)
        if not matches: missing.append(key)
        else: use.append(matches[0])
    if missing:
        raise CoverageMissing(f"F26B_NO_COMPLETE_COVERAGE grid={lat},{lon} missing={len(missing)} first={missing[0]}")
    return use


def _zip(files):
    out=io.BytesIO()
    with zipfile.ZipFile(out,"w",compression=zipfile.ZIP_STORED) as z:
        for name,body in sorted(files.items()):
            info=zipfile.ZipInfo(name,date_time=(1980,1,1,0,0,0))
            z.writestr(info,body)
    return out.getvalue()


def point_packet(directory, catalog_sha, request):
    """Export bounded portable raw point operands; keep full source/parent hashes."""
    receipts=select_receipts(directory,catalog_sha,request)
    lat,lon=db.request_grid(request)
    files={}; rows=[]
    with tempfile.TemporaryDirectory() as tmp:
        for r in receipts:
            meta,raw=db.read_tile(directory,r)
            i,j=meta["latitude"].index(lat),meta["longitude"].index(lon)
            ident=meta["identity"]
            point=db.write_tile(tmp,ident["scenario"],ident["year"],[lat],[lon],
                {k:v[:,i:i+1,j:j+1] for k,v in raw.items()},meta["sources"])
            files[point["file"]]=(Path(tmp)/point["file"]).read_bytes()
            rows.append({"tile":point,"parent":r})
    files["manifest.json"]=db.json_bytes({"schema":PACKET,"request":request.to_dict(),
        "catalog_sha256":catalog_sha,"rows":rows})
    packet=_zip(files)
    if len(packet)>MAX_POINT_PACKET: raise ValueError("F26B_POINT_PACKET_SIZE")
    return packet


def admit_point_packet(packet, expected, request):
    if len(packet)>MAX_POINT_PACKET or sha256(packet).hexdigest()!=expected:
        raise ValueError("F26B_PACKET_HASH_OR_SIZE")
    files=bounded_zip(packet,byte_limit=MAX_POINT_PACKET,member_limit=61)
    m=json.loads(files["manifest.json"])
    if m.get("schema")!=PACKET or m.get("request")!=request.to_dict() or not db.valid_hash(m.get("catalog_sha256")):
        raise ValueError("F26B_PACKET_REQUEST")
    rows=m["rows"]; receipts=[r["tile"] for r in rows]
    jobs=list(dict.fromkeys((s,y) for s,y,_ in request.jobs))
    lat,lon=db.request_grid(request)
    if len(rows)!=len(jobs) or set(files)!={r["file"] for r in receipts}|{"manifest.json"}:
        raise ValueError("F26B_PACKET_CENSUS")
    with tempfile.TemporaryDirectory() as tmp:
        for (scenario,year),row in zip(jobs,rows):
            r,parent=row["tile"],row["parent"]
            if (r["identity"]!=db.identity(scenario,year) or parent["identity"]!=r["identity"]
                    or r["latitude"]!=[lat] or r["longitude"]!=[lon]
                    or lat not in parent["latitude"] or lon not in parent["longitude"]
                    or not db.valid_hash(parent["sha256"]) or not db.valid_hash(r["sha256"])
                    or r["file"]!=r["sha256"]+".npz"):
                raise ValueError("F26B_PACKET_LINEAGE")
            (Path(tmp)/r["file"]).write_bytes(files[r["file"]])
        signals,proof=db.query(tmp,receipts,request)
    if "source_packet_sha256" in proof:
        proof["original_NCSS_packet_sha256"] = proof["source_packet_sha256"]
    proof.update(source_packet_sha256=expected,source_kind=PACKET,
        catalog_sha256=m["catalog_sha256"],parent_annual_tile_sha256=[r["parent"]["sha256"] for r in rows],
        original_netcdf_bytes_included=False, reference_daily_rows=365*(request.reference_window[1]-request.reference_window[0]+1),
        future_daily_rows=365*(request.future_window[1]-request.future_window[0]+1),
        temperature_operator="VERIFIED_TAS_EQUALS_DAILY_MIN_MAX_MIDRANGE_NOT_HOURLY_MEAN",
        q_operator="DAILY_SPECIFIC_HUMIDITY_TIME_MEAN_KG_PER_KG_MOIST_AIR",
        hurs_phase="NOT_CONFIRMED; SOURCE_PERCENT_CHANGE_DIAGNOSTIC_ONLY",
        reference_model_branch="historical through 2014; selected SSP from 2015 if needed",
        hourly_NASA_daily_equalities_claimed=False,
        monthly_operator="UTC daily seasonal signals transferred to fixed-local-standard monthly pattern")
    return signals,proof


@contextmanager
def configured_database():
    """Persistent mounted directory plus immutable catalogue pin, or shipped seed."""
    root=os.environ.get("IGE_F26_DATABASE_DIR"); pin=os.environ.get("IGE_F26_DATABASE_SHA256")
    if root or pin:
        if not root or not db.valid_hash(pin): raise ValueError("F26B_DATABASE_CONFIGURATION")
        yield Path(root),pin
        return
    if not SEED.is_file():
        raise CoverageMissing("F26B_NO_DATABASE_INSTALLED")
    raw=SEED.read_bytes()
    if sha256(raw).hexdigest()!=SEED_SHA: raise ValueError("F26B_SEED_HASH")
    files=bounded_zip(raw,byte_limit=8*1024**2,member_limit=150)
    pin=files.pop("catalog.sha256").decode()
    if not db.valid_hash(pin): raise ValueError("F26B_SEED_CATALOG")
    with tempfile.TemporaryDirectory() as tmp:
        for name,body in files.items():
            if not (name.endswith((".npz",".json")) and db.valid_hash(name.rsplit(".",1)[0])):
                raise ValueError("F26B_SEED_MEMBER")
            (Path(tmp)/name).write_bytes(body)
        yield Path(tmp),pin


def coverage_info(request):
    """Metadata-only preflight; actual payload hashes are rechecked on Build."""
    with configured_database() as (root,pin):
        rows=select_receipts(root,pin,request)
    return {"annual_tiles":len(rows),"grid":list(db.request_grid(request)),"catalog_sha256":pin}


def acquire_local(request):
    with configured_database() as (root,pin):
        return point_packet(root,pin,request)


def seed_archive(directory, receipts):
    root=Path(directory); pin=publish_catalog(root,receipts)
    names={r["file"] for r in receipts}|{pin+".json"}
    cat=_pinned_json(root/(pin+".json"),pin)
    names.update(row["sha256"]+".json" for row in cat["annual"].values())
    return _zip({**{n:(root/n).read_bytes() for n in names},"catalog.sha256":pin.encode()})


def build_global_year(directory, source_directory, manifest, scenario, year, *, side=32,
                      latitude=None, longitude=None):
    """One offline annual pass; source SHA verified before/after, bounded hyperslabs.

    Use canonical full NASA domain by default; regional axes are useful for
    controlled commissioning. Never publish a partial annual manifest on error.
    """
    if not 1<=side<=db.MAX_SIDE: raise ValueError("F26B_TILE_SIDE")
    db.identity(scenario,year)
    if set(manifest)!=set(SPECS): raise ValueError("F26_SOURCE_CENSUS")
    lat=np.arange(-59.875,90,.25) if latitude is None else np.asarray(latitude,dtype=float)
    lon=np.arange(-179.875,180,.25) if longitude is None else np.asarray(longitude,dtype=float)
    if not len(lat) or not len(lon) or not np.all(np.diff(lat)==.25) or not np.all(np.diff(lon)==.25):
        raise ValueError("F26B_BUILD_AXES")
    for axis,is_lat in ((lat,True),(lon,False)):
        for start in range(0,len(axis),side): db.grid_axis(axis[start:start+side],latitude=is_lat)
    req=SignalRequest(float(lat[0]),float(lon[0]),scenario=scenario if scenario!="historical" else "ssp245")
    root=Path(source_directory); paths={}; sources={}; receipts=[]
    with ExitStack() as stack:
        datasets={}
        for var in SPECS:
            row=manifest[var]; cat=root/f"catalog_{scenario}_{var}.xml"
            if cat.stat().st_size>2*1024**2: raise ValueError("F26_CATALOG_SIZE")
            raw=cat.read_bytes()
            if sha256(raw).hexdigest()!=row["catalog_sha256"]: raise ValueError("F26_CATALOG_HASH")
            path=catalog_path(raw,req,scenario,year,var); nc=root/path.rsplit("/",1)[1]
            checksum=db.digest(nc)
            if checksum!=row["sha256"]: raise ValueError("F26_NETCDF_HASH")
            paths[var]=nc
            ds=datasets[var]=stack.enter_context(db.open_netcdf(nc))
            for key,expected in (("source_id",db.MODEL),("variant_label",db.MEMBER),("experiment_id",scenario)):
                if hasattr(ds,key) and db._text(getattr(ds,key))!=expected: raise ValueError("F26_NETCDF_SOURCE_IDENTITY")
            sources[var]=dict(kind="original_netcdf",sha256=checksum,bytes=nc.stat().st_size,
                catalog_sha256=row["catalog_sha256"],catalog_path=path,catalog_url=catalog_url(req,scenario,var),
                url=f"{ROOT}/fileServer/{path}")
        # A 0..360 native longitude axis wraps at zero in normalized order.
        # Never construct a tile across that source discontinuity.
        lon_blocks=[part[j:j+side] for part in (lon[lon<0],lon[lon>=0])
                    for j in range(0,len(part),side)]
        for i in range(0,len(lat),side):
            for b in lon_blocks:
                a=lat[i:i+side]
                values={v:db._extract_dataset(datasets[v],v,year,a,b) for v in SPECS}
                receipts.append(db.write_tile(directory,scenario,year,a,b,values,sources))
    if any(db.digest(paths[v])!=sources[v]["sha256"] for v in SPECS):
        raise ValueError("F26_SOURCE_CHANGED_DURING_READ")
    return receipts
