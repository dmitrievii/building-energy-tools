"""IGE F2.4 HF1: discover core-state donors without a national boundary.

Only original actual-year nominal nodes may enter the existing P8.2F engine.
Provider catalogue availability is not observation admission. Every acquired
donor is replayed through its original parser; no annual field is gap-filled.
"""
from dataclasses import replace
from hashlib import sha256
import gzip
import io
import zipfile

import numpy as np
import pandas as pd

from . import dwd, geosphere as geo
from .climate_model import ClimateLocation
from .engine.historical import json_bytes
from .engine.point_interpolation import T, P, RH, E, PointDonor, distance_km, qualify_donor, saturation_buck_hpa
from .engine.station_epw_admission import StationField, StationYearRequest, assess_station_year
from .geosphere_station_year import RESOURCE, _zip, run_station_year, read_sources

MODE = "MEASURED_NETWORKS"
SOURCE_LABEL = "All available measured station networks"
DWD_KIND = "DWD_CDC_10MIN_NOMINAL_NODES_BUCK_RH"
GEO_KIND = "GEOSPHERE_H1_ENDPOINTS_BUCK_RH_ASSUMPTION"
DWD_DIR = dwd.BASE + "air_temperature/historical/"
DWD_META = DWD_DIR + "zehn_min_tu_Beschreibung_Stationen.txt"
DWD_DOC = dwd.BASE + "air_temperature/DESCRIPTION_obsgermany_climate_10min_air_temperature_en.pdf"
DWD_QC = "DWD_CDC_V24_03_QN10_COMPLETED_REPORT_CONTROL"
DWD_FLAG = "quality_flag__dwd_air_temperature_QN"
MAX_BYTES = 128 * 1024**2
CORE = (T, P, RH)


def _dwd_catalogue(files):
    rows = dwd.parse_station_metadata(files["dwd.catalog.txt"])
    archives = dwd.parse_archive_index("air_temperature", files["dwd.index.html"].decode("utf-8"), 10, rows)
    return rows, archives


def _dwd_archives(request, station_id, archives):
    ends = request.utc_starts + pd.Timedelta(hours=1)
    return tuple(a for a in archives if a.station_id == station_id and
                 a.start <= ends[-1] and a.end + pd.Timedelta(days=1) > ends[0])


def _dwd_packet(request, station_id, archives, get=dwd._get):
    bodies = {}
    for i, archive in enumerate(_dwd_archives(request, station_id, archives)):
        bodies[f"archive_{i:02d}.zip"] = get(archive.url)
        if sum(map(len, bodies.values())) > MAX_BYTES:
            raise ValueError("S1_DWD_SOURCE_BUDGET")
    if not bodies:
        raise ValueError("S1_DWD_HISTORICAL_ARCHIVE_MISSING")
    return _zip(bodies)


def _dwd_donor(request, station_id, packet, files):
    rows, archives = _dwd_catalogue(files)
    matches = rows[rows.station_id.eq(station_id)]
    if len(matches) != 1:
        raise ValueError("S1_DWD_STATION_IDENTITY")
    row = matches.iloc[0]
    ends = request.utc_starts + pd.Timedelta(hours=1)
    selected = _dwd_archives(request, station_id, archives)
    names = [f"archive_{i:02d}.zip" for i in range(len(selected))]
    parts = []
    with zipfile.ZipFile(io.BytesIO(packet)) as z:
        if sorted(z.namelist()) != sorted(names) or not names or sum(m.file_size for m in z.infolist()) > MAX_BYTES:
            raise ValueError("S1_DWD_ARCHIVE_CENSUS")
        for a, name in zip(selected, names):
            frame = dwd.parse_product_zip(a, z.read(name), CORE, ends[0], ends[-1])
            parts.append(frame.loc[frame.index.isin(ends)])
    frame = pd.concat(parts).sort_index()
    # Identical overlaps may be de-duplicated; contradictory values/QC cannot.
    for _, group in frame.loc[frame.index.duplicated(False)].groupby(level=0):
        if len(group.drop_duplicates()) != 1:
            raise ValueError("S1_DWD_CONFLICTING_ARCHIVE_OVERLAP")
    frame = frame.loc[~frame.index.duplicated()]
    location = ClimateLocation(float(row.latitude), float(row.longitude), float(row.elevation_m),
                               str(row["name"]), str(row.state), "DEU", station_id)
    height = "DWD published nominal station altitude; historical relocation and sensor datum unconfirmed"
    fields = {name: StationField(unit, code, "published_nominal_node", height, DWD_DOC,
        quality_column=DWD_FLAG, quantity_definition=quantity, accepted_quality_codes=(10,),
        quality_policy_id=DWD_QC) for name, unit, code, quantity in (
            (T, "°C", "TT_10", "air_temperature_2m"), (P, "Pa", "PP_10", "absolute_station_pressure"),
            (RH, "%", "RF_10", "relative_humidity"))}
    r = StationYearRequest(station_id, request.year, request.utc_offset_minutes,
                           str(row["name"]).replace(",", ";").replace("\n", " ").replace("\r", " ")[:120])
    metadata = {"source_packet_sha256": sha256(packet).hexdigest(),
                "archive_urls": [a.url for a in selected],
                "catalogue_sha256": sha256(files["dwd.catalog.txt"]).hexdigest(),
                "index_sha256": sha256(files["dwd.index.html"]).hexdigest(),
                "reference_contract": "published 10-minute nominal UTC state at exact hourly endpoint; no averaging",
                "qc_policy": DWD_QC}
    assessment = assess_station_year(r, location, frame, fields, source_id="DWD_CDC_10MIN", source_metadata=metadata)
    report = assessment.report
    blocked = tuple(report["global_blockers"]) + tuple(
        "DWD_CORE_NOT_ADMITTED_" + f["field"] for f in report["fields"]
        if f["field"] in CORE and f["status"] != "ADMITTED")
    values = assessment.hourly[list(CORE)].copy()
    values[E] = np.nan
    good = values[T].between(-75, 65) & values[RH].between(0, 105)
    values.loc[good, E] = values.loc[good, RH].to_numpy()/100*saturation_buck_hpa(values.loc[good, T])
    return PointDonor("dwd:"+station_id, location, values, request.year, location.elevation_m,
        location.elevation_m, height, True, sha256(packet).hexdigest(), DWD_KIND, blocked,
        source_admission=report, source_gaps_csv_gz=gzip.compress(assessment.gaps.to_csv(index=False).encode(), mtime=0))


def _geo_donor(request, station_id, packet):
    from .point_interpolation import donor_from_station_year
    original, _ = read_sources(packet, sha256(packet).hexdigest())
    r = StationYearRequest(**original["request"])
    if (r.station_id, r.year, r.utc_offset_minutes) != (station_id, request.year, request.utc_offset_minutes):
        raise ValueError("S1_REPLAY_STATION_YEAR_OR_OFFSET_MISMATCH")
    product = run_station_year(r, source_packet=packet, expected_sha256=sha256(packet).hexdigest())
    return replace(donor_from_station_year(product), station_id="geosphere:"+station_id)


def replay_donor(request, entry, files):
    identity = entry["station_id"]
    provider, station_id = identity.split(":", 1)
    packet = files[entry["file"]]
    if provider == "geosphere":
        return _geo_donor(request, station_id, packet)
    if provider == "dwd":
        return _dwd_donor(request, station_id, packet, files)
    raise ValueError("S1_UNADMITTED_NETWORK")


def _candidate(request, provider, sid, name, lat, lon, height, reason=None):
    if not np.isfinite([lat, lon]).all():
        return None
    d = distance_km(request.latitude, request.longitude, float(lat), float(lon))
    if d > 100:
        return None
    identity = provider+":"+str(sid)
    if request.excluded_station_id == identity or (provider == "geosphere" and request.excluded_station_id == str(sid)):
        reason = "TARGET_STATION_EXCLUDED"
    if height is None or not np.isfinite(height) or abs(height-request.elevation_m)>1500:
        reason = "METADATA_HEIGHT_UNAVAILABLE_OR_OUTSIDE_OPERATIONAL_DIFFERENCE"
    return {"station_id": identity, "name": str(name), "distance_km": d, "reason": reason}


def _discover(request, files, errors):
    """Only hourly-capable core collections, independent provider failure domains."""
    from .meteoswiss_networks import NETWORKS, collection_metadata, network_fetch
    candidates = []
    ends = request.utc_starts + pd.Timedelta(hours=1)
    try:
        captured = []
        meta = geo.fetch_metadata(resource_id=RESOURCE, response_capture=lambda url, query, body: captured.append(body))
        if len(captured) != 1:
            raise ValueError("S1_GEOSPHERE_METADATA_CAPTURE")
        files["geo.catalog.json"] = captured[0]
        for s in geo.parse_stations(meta):
            lo, hi = pd.to_datetime(s.valid_from, utc=True), pd.to_datetime(s.valid_to, utc=True)
            reason = ("COMBINED_SERIES_NOT_ONE_FIXED_SITE" if s.station_type == "COMBINED" else
                "METADATA_VALIDITY_DOES_NOT_COVER_YEAR" if pd.isna(lo) or pd.isna(hi) or lo>ends[0] or hi<ends[-1] else None)
            v = _candidate(request,"geosphere",s.station_id,s.name,s.latitude,s.longitude,s.elevation_m,reason)
            if v: candidates.append(v)
    except Exception as exc:
        errors["geosphere"] = str(exc)
    try:
        files["dwd.catalog.txt"] = dwd._get(DWD_META)
        files["dwd.index.html"] = dwd._get(DWD_DIR)
        rows, archives = _dwd_catalogue(files)
        by_id = {}
        for a in archives:
            by_id.setdefault(a.station_id, []).append(a)
        for row in rows.itertuples():
            selected = _dwd_archives(request,row.station_id,by_id.get(row.station_id,()))
            lo = pd.to_datetime(row.metadata_start,format="%Y%m%d",utc=True)
            hi = pd.to_datetime(row.metadata_end,format="%Y%m%d",utc=True)+pd.Timedelta(days=1)
            reason = None
            if (not selected or min(a.start for a in selected)>ends[0] or
                max(a.end for a in selected)+pd.Timedelta(days=1)<=ends[-1] or lo>ends[0] or hi<=ends[-1]):
                reason = "METADATA_OR_HISTORICAL_ARCHIVE_DOES_NOT_COVER_YEAR"
            v = _candidate(request,"dwd",row.station_id,row.name,row.latitude,row.longitude,row.elevation_m,reason)
            if v: candidates.append(v)
    except Exception as exc:
        errors["dwd"] = str(exc)
    try:
        # SwissMetNet is the only original Swiss network with the three core
        # state variables. Other Swiss networks offer aggregates/precipitation.
        # Its current native adapter explicitly reports provider QC unknown;
        # original 10-min data can contain uncorrected errors. Never equate
        # archive age or numeric bounds with a reviewed observation.
        n = NETWORKS["smn"]
        receipts = {}
        def fetch(url):
            body = network_fetch(n,url)
            name = "ch.metadata_"+str(len(receipts))+".bin"
            files[name] = body
            receipts[name] = {"url":url,"sha256":sha256(body).hexdigest()}
            return body
        frames, _ = collection_metadata(n,fetch=fetch)
        files["ch.metadata_receipts.json"] = json_bytes(receipts)
        for row in frames["normalized_stations"].itertuples():
            v = _candidate(request,n.dataset_key,row.station_id,row.name,row.latitude,row.longitude,row.elevation_m,
                           "METEOSWISS_NATIVE_SAMPLE_QC_NOT_ESTABLISHED")
            if v: candidates.append(v)
    except Exception as exc:
        errors["meteoswiss"] = str(exc)
    return sorted(candidates,key=lambda v:(v["distance_km"],v["station_id"]))


def acquire(request, progress, required_station_ids=()):
    from .point_interpolation import _source_inputs, donor_from_station_year
    files, errors = {}, {}
    candidates = _discover(request, files, errors)
    census = [v for v in candidates if v["reason"]]
    eligible = [v for v in candidates if not v["reason"] and
                (not required_station_ids or v["station_id"] in required_station_ids)]
    donors, entries = [], []
    archives = _dwd_catalogue(files)[1] if any(v["station_id"].startswith("dwd:") for v in eligible) else ()
    for number, v in enumerate(eligible[:20], 1):
        identity = v["station_id"]
        provider, sid = identity.split(":",1)
        progress(f"Checking donor {identity.replace(chr(58), chr(47))}: {v['name']} ({number}/20)")
        try:
            if provider == "geosphere":
                r = StationYearRequest(sid,request.year,request.utc_offset_minutes,
                    v["name"].replace(",",";").replace("\n"," ").replace("\r"," ")[:120])
                def station_progress(event):
                    if event.get("event") in ("batch_start","batch_complete","retry","split"):
                        progress(f"{v['name']}: source {event['event']} · batch {event.get('batch_number', '?')}/{event.get('total_batches', '?')}")
                product = run_station_year(r,original_metadata_body=files["geo.catalog.json"],progress=station_progress)
                packet = product.files["sources.zip"]
                donor = replace(donor_from_station_year(product),station_id=identity)
            elif provider == "dwd":
                packet = _dwd_packet(request,sid,archives)
                donor = _dwd_donor(request,sid,packet,files)
            else:
                raise ValueError("S1_UNADMITTED_NETWORK")
        except Exception as exc:
            census.append({**v,"reason":"SOURCE_ACQUISITION_FAILED","detail":str(exc)})
            continue
        name = f"station_{len(entries):02d}.sources.zip"
        if sum(map(len,files.values()))+len(packet)>MAX_BYTES:
            raise ValueError("S1_ORIGINAL_SOURCE_COLLECTION_LIMIT")
        files[name] = packet
        entries.append({"file":name,"station_id":identity})
        donors.append(donor)
        admitted = sum(qualify_donor(request,d)["eligible"] for d in donors)
        progress(f"{v['name']}: {admitted}/4 complete core donor years admitted after {number} checks")
        if admitted>=4:
            break
    if required_station_ids:
        for sid in required_station_ids:
            if sid not in {d.station_id for d in donors}:
                census.append({"station_id":sid,"reason":"FIXED_NETWORK_STATION_NOT_ACQUIRED"})
    extra = {"candidate_metadata_exclusions":census,"provider_discovery_errors":errors,
             "provider_discovery_scope":["geosphere","dwd","meteoswiss:smn"],
             "candidate_metadata_count":len(candidates),"candidate_metadata_census":candidates,"search_exhaustive_beyond_nearest_twenty_eligible_metadata_sites":False,
             "swiss_admission":"BLOCKED_UNTIL_NATIVE_SAMPLE_QC_CONTRACT_QUALIFIED",
             "national_boundary_filter":False}
    files["search_census.json"] = json_bytes(extra)
    if sum(map(len,files.values()))>MAX_BYTES:
        raise ValueError("S1_ORIGINAL_SOURCE_COLLECTION_LIMIT")
    return donors,_source_inputs(request,MODE,entries,files),extra
