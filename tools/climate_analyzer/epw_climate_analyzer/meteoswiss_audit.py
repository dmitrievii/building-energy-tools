"""R2.33C2A exhaustive metadata/asset catalogue audit and bounded payload probes.

No inferred quality flag is treated as an official quality decision.
No provider parameters are silently discarded from audit evidence.
"""
from __future__ import annotations

import hashlib
import json
import re
from collections import Counter
from pathlib import Path
import pandas as pd
import numpy as np

from .meteoswiss import (STAC, META, RESOLUTIONS, LIFECYCLES, _official,
                        fetch_bytes, read_csv, parse_stations, assets_from_item,
                        parse_observations)
from .meteoswiss_physics import FIELDS, _column, inventory_windows, parameter_dictionary

FLAG_HINT = re.compile(r"flag|quality|status|qualit|(?:^|_)qn(?:_|$)", re.I)


def all_items(fetch=fetch_bytes):
    url = f"{STAC}/items"
    seen, ids = set(), set()
    for _ in range(100):
        if url in seen:
            raise ValueError("STAC pagination cycle")
        seen.add(url)
        page = json.loads(fetch(_official(url)))
        if not isinstance(page.get("features"), list):
            raise ValueError("Missing STAC features")
        for item in page["features"]:
            key = item["id"]
            if key in ids:
                raise ValueError("Duplicate STAC item")
            ids.add(key)
            yield item
        links = [x["href"] for x in page.get("links", []) if x.get("rel") == "next"]
        if not links:
            return
        if len(links) != 1:
            raise ValueError("Ambiguous STAC pagination")
        url = links[0]
    raise ValueError("STAC pagination budget exhausted")


def metadata_snapshot(fetch=fetch_bytes):
    collection = json.loads(fetch(STAC))
    if collection.get("id") != STAC.rsplit("/", 1)[-1]:
        raise ValueError("Wrong official collection")
    frames, evidence = {}, {}
    for key, url in META.items():
        name = url.rsplit("/", 1)[-1]
        asset = collection.get("assets", {}).get(name)
        if not asset or asset["href"] != url:
            raise ValueError("Metadata asset missing/mismatched: " + name)
        data = fetch(url)
        digest = hashlib.sha256(data).hexdigest()
        checksum = asset.get("file:checksum")
        if checksum and checksum != "1220" + digest:
            raise ValueError("Metadata checksum mismatch: " + name)
        frame = read_csv(data)
        frames[key] = frame
        evidence[key] = {"url": url, "sha256": digest, "stac_checksum": checksum,
                         "updated": asset.get("updated"), "columns": list(frame.columns),
                         "source_headers": list(frame.attrs.get("source_csv_headers", ())),
                         "rows": len(frame),
                         "missing_by_column": {c: int(frame[c].isna().sum()) for c in frame},
                         "records": json.loads(frame.to_json(orient="records", force_ascii=False))}
    return frames, evidence


def parameter_audit(parameters, inventory, stations):
    """Enumerate all dictionary rows, not just mapped core quantities."""
    code = _column(parameters, ("parameter_shortname","parameter_id","parameter","parameter_code","parameter_abbr"))
    unit = _column(parameters, ("parameter_unit","unit","unit_of_measurement"))
    gran = _column(parameters, ("parameter_granularity","granularity","parameter_resolution","parameter_time_interval","time_interval"))
    dtype = _column(parameters, ("parameter_datatype","parameter_data_type","data_type","datatype"))
    precision = _column(parameters, ("parameter_decimals","parameter_decimalplaces","parameter_decimal_places","decimal_places","decimalplaces"))
    ic = _column(inventory, ("parameter_shortname","parameter_id","parameter","parameter_code","parameter_abbr"))
    sc = _column(inventory, ("station_abbr","station_id","station"))
    if parameters[code].isna().any() or parameters[code].duplicated().any():
        raise ValueError("Missing or duplicate parameter codes")
    known_codes = set(parameters[code].astype(str))
    inventory_codes = set(inventory[ic].dropna().astype(str))
    known_stations = set(stations.station_id.astype(str))
    inventory_stations = set(inventory[sc].dropna().astype(str).str.upper())
    rows = []
    for _, row in parameters.iterrows():
        p = str(row[code])
        res = str(row[gran])
        rows.append({"code": p, "resolution_raw": res,
                     "unit": None if pd.isna(row[unit]) else str(row[unit]),
                     "data_type": None if pd.isna(row[dtype]) else str(row[dtype]),
                     "decimal_places": None if pd.isna(row[precision]) else str(row[precision]),
                     "inventory_station_count": int(inventory.loc[inventory[ic].eq(p),sc].nunique()),
                     "candidate_canonical_mapping": [r for r, f in FIELDS.items() if p in f],
                     "quality_name_candidate": bool(FLAG_HINT.search(p))})
    # Parse every station's inventory windows; fail on ambiguous schema or dates.
    windows = {s: inventory_windows(inventory, s) for s in sorted(inventory_stations)}
    return {"parameters": rows, "resolution_counts": dict(Counter(x["resolution_raw"] for x in rows)),
            "unknown_inventory_codes": sorted(inventory_codes-known_codes),
            "unknown_inventory_stations": sorted(inventory_stations-known_stations),
            "stations_with_parsed_inventory": len(windows),
            "inventory_rows": len(inventory)}


def native_bounds(index, resolution, *, daily_kind=None):
    """Calendar boundaries, separate from instantaneous sample semantics."""
    idx = pd.DatetimeIndex(index)
    if idx.tz is None or idx.hasnans or idx.has_duplicates:
        raise ValueError("Unique UTC-aware timestamps required")
    idx = idx.tz_convert("UTC")
    if resolution == "t":
        if (idx.minute % 10 != 0).any():
            raise ValueError("Invalid ten-minute cadence")
        end, start = idx, idx-pd.Timedelta(minutes=10)
    elif resolution == "h":
        end = idx + pd.to_timedelta(np.where(idx.year < 2018,40,0),unit="min")
        start = end-pd.Timedelta(hours=1)
    elif resolution == "d":
        if daily_kind not in ("ordinary","precipitation_snow"):
            raise ValueError("Daily parameter-specific semantics required")
        start = idx + pd.Timedelta(hours=6 if daily_kind=="precipitation_snow" else 0)
        end = start + pd.Timedelta(days=1)
    elif resolution == "m":
        start, end = idx, idx+pd.offsets.MonthBegin(1)
    elif resolution == "y":
        start, end = idx, idx+pd.offsets.YearBegin(1)
    else:
        raise ValueError("Unsupported resolution")
    return pd.DataFrame({"start":start,"end":end,"hours":(end-start)/pd.Timedelta(hours=1)},index=idx)


def quality_context(asset, parameter_code):
    """Documented source caveats, not observed per-value provider flags."""
    return {"lifecycle": asset.lifecycle,
            "official_per_value_quality": "not_established",
            "realtime_preliminary": asset.lifecycle=="now",
            "automatic_snow_not_official": parameter_code.startswith("htoaut"),
            "extended_precipitation_review": asset.resolution in ("d","m") and parameter_code.startswith(("rre","rka")),
            "review_policy": "normally_five_days_not_certification"}


def probe_payload(asset, known_codes, fetch=fetch_bytes):
    data = fetch(asset.href)
    raw = read_csv(data)
    frame = parse_observations(data,asset.station_id,asset.resolution)
    columns = {}
    for c in frame:
        source = raw[c]
        numeric = pd.to_numeric(source,errors="coerce")
        finite = np.isfinite(numeric.to_numpy(dtype=float,na_value=np.nan))
        columns[c] = {"nonmissing": int(source.notna().sum()),
                      "missing": int(source.isna().sum()),
                      "numeric_finite": int(finite.sum()),
                      "nonnumeric": int((source.notna() & numeric.isna()).sum()),
                      "known_parameter": c in known_codes,
                      "flag_name_candidate": bool(FLAG_HINT.search(c)),
                      "quality_context": quality_context(asset,c)}
        if columns[c]["flag_name_candidate"] or c not in known_codes or columns[c]["nonnumeric"]:
            values = source.dropna().unique()
            columns[c]["distinct_value_count"] = len(values)
            columns[c]["sample_values"] = [str(x) for x in values[:30]]
    return {"station":asset.station_id,"resolution":asset.resolution,"lifecycle":asset.lifecycle,
            "name":asset.name,"url":asset.href,"sha256":hashlib.sha256(data).hexdigest(),
            "records":len(frame),"first":str(frame.index.min()),"last":str(frame.index.max()),
            "source_headers":list(raw.attrs.get("source_csv_headers", ())),
            "columns":columns}


def audit_live(directory, fetch=fetch_bytes):
    """Exhaustive metadata and STAC enumeration; representative payloads only."""
    directory=Path(directory)
    directory.mkdir(parents=True,exist_ok=True)
    def write(name,obj):
        (directory/name).write_text(json.dumps(obj,ensure_ascii=False,indent=2),encoding="utf-8")
    frames,evidence=metadata_snapshot(fetch)
    write("metadata.json",evidence)
    # Capture raw metadata evidence before attempting any schema interpretation.
    stations=parse_stations(fetch(META["stations"]))
    catalogue=[]
    assets=[]
    for item in all_items(fetch):
        station=str(item["id"]).upper()
        found=assets_from_item(item,station,include_now=True)
        assets.extend(found)
        catalogue.append({"item_id":item["id"],"all_asset_keys":list(item.get("assets",{})),
                          "recognized":[a.__dict__ for a in found],
                          "unrecognized_csv":[k for k in item.get("assets",{}) if k.endswith(".csv") and k not in {a.name for a in found}]})
    write("stac_catalogue.json",catalogue)
    try:
        inventory=parameter_audit(frames["parameters"],frames["datainventory"],stations)
    except Exception as exc:
        write("parameter_schema_error.json",{"error":str(exc)})
        raise
    write("parameter_audit.json",inventory)
    known={x["code"] for x in inventory["parameters"]}
    probes=[]
    errors=[]
    # Probe every published lifecycle/resolution combination, at three distinct
    # stations where available, including both recent and archived payloads.
    combinations=sorted({(a.resolution,a.lifecycle) for a in assets})
    for r,l in combinations:
        candidates=[a for a in assets if (a.resolution,a.lifecycle)==(r,l)]
        by_station={}
        for a in sorted(candidates,key=lambda x:x.name):
            by_station[a.station_id]=a
        chosen=[by_station[s] for s in ("BER","LUG","DAV") if s in by_station]
        chosen.extend(by_station[s] for s in sorted(by_station) if s not in {a.station_id for a in chosen} and len(chosen)<3)
        for a in chosen:
            try:
                probes.append(probe_payload(a,known,fetch))
            except Exception as exc:
                errors.append({"asset":a.name,"error":str(exc)})
            write("payload_probes.json",{"probes":probes,"errors":errors})
    expected={(r,l) for r,ls in LIFECYCLES.items() for l in ls}
    actual=set(combinations)
    # The official HAI example links a single native monthly archive.
    # A single monthly archive is an alternative to historical+recent,
    # not proof that all stations or years are covered.
    if ("m","single") in actual:
        expected -= {("m","historical"),("m","recent")}
    unknown=[x for x in catalogue if x["unrecognized_csv"]]
    unknown_columns=sorted({c for p in probes for c,x in p["columns"].items() if not x["known_parameter"]})
    observed_flag_candidates=sorted({c for p in probes for c,x in p["columns"].items() if x["flag_name_candidate"]})
    summary={"station_metadata_count":len(stations),"stac_item_count":len(catalogue),
             "asset_count":len(assets),"parameter_count":len(known),"inventory_rows":inventory["inventory_rows"],
             "missing_lifecycle_combinations":sorted(expected-actual),
             "unknown_asset_items":len(unknown),"unknown_payload_columns":unknown_columns,
             "observed_flag_name_candidates":observed_flag_candidates,
             "payload_probes":len(probes),"payload_errors":errors,
             "payload_scope":"representative, not every archive",
             "official_quality_flag_semantics":"not established by name or age"}
    write("summary.json",summary)
    if (expected-actual or errors or unknown or inventory["unknown_inventory_codes"]
        or inventory["unknown_inventory_stations"] or unknown_columns):
        raise ValueError("Unresolved source audit discrepancies; see evidence")
    return summary


def load_native_reference_period(station, resolution, start, end, *, include_now=False,
                                 fetch=fetch_bytes, max_assets=24):
    """All five native resolutions. Select by UTC reference time, no resampling.

    Lifecycle overlap is explicit: identical rows deduplicate, conflicts refuse.
    A now request is opt-in and remains provisional in provenance.
    """
    from .meteoswiss import discover_assets, load_asset
    from .meteoswiss_physics import merge_native
    if resolution not in RESOLUTIONS or max_assets < 1:
        raise ValueError("Invalid resolution or asset budget")
    lo, hi = pd.Timestamp(start), pd.Timestamp(end)
    if lo.tz is None or hi.tz is None or hi < lo:
        raise ValueError("Ordered timezone-aware reference bounds required")
    lo,hi = lo.tz_convert("UTC"),hi.tz_convert("UTC")
    selected=[]
    for a in discover_assets(station,fetch,include_now=include_now):
        if a.resolution!=resolution:
            continue
        years=re.search(r"historical_(\d{4})-(\d{4})",a.name)
        if years and (int(years[1])>hi.year or int(years[2])<lo.year):
            continue
        selected.append(a)
    if not selected or len(selected)>max_assets:
        raise ValueError("No matching archive or asset budget exceeded")
    frames=[]
    manifest=[]
    for a in selected:
        f=load_asset(a,fetch)
        subset=f.loc[(f.index>=lo)&(f.index<=hi)].copy()
        if not subset.empty:
            frames.append(subset)
            manifest.append({"url":a.href,"lifecycle":a.lifecycle,"rows":len(subset)})
    if not frames:
        raise ValueError("No native reference timestamps in request")
    result=merge_native(frames)
    result.attrs.pop("archive_lifecycle",None)
    result.attrs["archive_manifest"]=manifest
    result.attrs["contains_now"]=any(a["lifecycle"]=="now" for a in manifest)
    result.attrs["requested_start_utc"]=str(lo)
    result.attrs["requested_end_utc"]=str(hi)
    return result
