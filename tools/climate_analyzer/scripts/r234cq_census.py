"""Live research receipt: native metadata census and precipitation diagnostics.

Run from tools/climate_analyzer: python -m scripts.r234cq_census
No production admission; no equivalence assertion based on numerical agreement.
"""
from datetime import datetime, date, timezone
from pathlib import Path
import argparse
import hashlib
import json

import pandas as pd

from epw_climate_analyzer import geosphere as geo
from epw_climate_analyzer.geosphere_calendar import GeoSphereCalendarAdapter, ALL_COLLECTIONS
from epw_climate_analyzer.calendar_semantics import census
from epw_climate_analyzer.calendar_conservation import derive, compare_native
from epw_climate_analyzer.provider_contract import ProviderRegistry, StationKey, ObservationRequest
from epw_climate_analyzer.temporal_contract import Resolution


def write_json(path, value):
    payload=json.dumps(value,ensure_ascii=False,indent=2,sort_keys=True,allow_nan=False).encode("utf-8")
    path.write_bytes(payload)
    return hashlib.sha256(payload).hexdigest()


def records(frame, resolution, field, *, dry_day_code_verified=False):
    """Diagnostic values only; original native dataset is never mutated."""
    rows=[]
    for t,v in frame[field].items():
        value=float(v) if pd.notna(v) else None
        if field=="rr" and value is not None and value<0:
            if resolution==Resolution.DAILY and dry_day_code_verified and value==-1.0:
                value=0.0
            else:
                raise ValueError("Unreviewed negative precipitation code")
        rows.append((date(t.year,t.month,1) if resolution==Resolution.MONTHLY else t.date(),value))
    return rows


def run(out, station_id, year):
    out.mkdir(parents=True,exist_ok=True)
    adapter=GeoSphereCalendarAdapter()
    keys=[key for key in ALL_COLLECTIONS if key.resolution in
          (Resolution.DAILY,Resolution.MONTHLY,Resolution.ANNUAL)]
    registry=ProviderRegistry()
    registry.register(adapter)
    summary={"retrieved_utc":datetime.now(timezone.utc).isoformat(),
             "station_id":station_id,"year":year,"resources":{},"diagnostics":[],"errors":[]}
    datasets={}
    dry_day_code_verified=False
    for key in keys:
        try:
            meta=adapter.metadata(key)
            digest=write_json(out/(key.collection+"_metadata.json"),meta)
            parameters=geo.parse_parameters(meta)
            rows=census(key.collection,parameters)
            write_json(out/(key.collection+"_census.json"),rows)
            stations=adapter.stations(key)
            resource={"metadata_sha256":digest,"fields":len(rows),"stations":len(stations),
                      "physical_or_native_fields":sum(not r["native_id"].endswith("_flag") for r in rows),
                      "candidate_rules":sum(r["candidate_operator"] is not None for r in rows)}
            summary["resources"][key.collection]=resource
            sk=StationKey(key,station_id)
            matches=[s for s in stations if s.key==sk]
            if len(matches)!=1:
                raise ValueError("Selected station does not have unique resource identity")
            # Daily/monthly rr is a known candidate from the metadata mirror;
            # annual rr is tested only if it exists with the identical unit.
            if "rr" not in parameters or parameters["rr"].unit.strip().lower()!="mm":
                raise ValueError("Native precipitation field rr [mm] not verified")
            flags=("rr_flag",) if "rr_flag" in parameters and parameters["rr_flag"].unit.strip().lower()=="code" else ()
            req=ObservationRequest(sk,("rr",),datetime(year,1,1,tzinfo=timezone.utc),
                                   datetime(year+1,1,1,tzinfo=timezone.utc),flags)
            registry.admit(key)
            bound=registry.fetch_bound(req)
            ds=bound.dataset
            datasets[key.resolution]=ds
            if key.resolution==Resolution.DAILY:
                desc=parameters["rr"].description.casefold().replace(" ","")
                dry_day_code_verified=("-1=keinniederschlag" in desc)
                resource["daily_dry_day_code_verified"]=dry_day_code_verified
                resource["daily_dry_day_count"]=int(ds.data["rr"].eq(-1).sum())
                resource["daily_raw_numeric_sum_mm"]=float(ds.data["rr"].sum())
                resource["diagnostic_note"]="Daily rr -1 = no precipitation; zero denotes trace <0.1 mm. Raw CSV retained."
            raw=ds.data.to_csv(index=True).encode("utf-8")
            (out/(key.collection+"_rr.csv")).write_bytes(raw)
            resource.update({"station_name":ds.location.city,"latitude":ds.location.latitude,
                             "longitude":ds.location.longitude,"records":len(ds.data),
                             "rr_metadata":next(r for r in rows if r["native_id"]=="rr"),
                             "numeric_csv_sha256":hashlib.sha256(raw).hexdigest(),
                             "source":ds.provenance.source_reference})
        except Exception as exc:
            summary["errors"].append({"resource":key.collection,"error":str(exc)})
    a,b=date(year,1,1),date(year+1,1,1)
    if Resolution.DAILY in datasets and Resolution.MONTHLY in datasets:
        day=records(datasets[Resolution.DAILY].data,Resolution.DAILY,"rr",dry_day_code_verified=dry_day_code_verified)
        mon=dict(records(datasets[Resolution.MONTHLY].data,Resolution.MONTHLY,"rr"))
        for month in range(1,13):
            first=date(year,month,1)
            stop=date(year+(month==12),1 if month==12 else month+1,1)
            reduced=derive([(k,v) for k,v in day if first<=k<stop],start=first,stop=stop,
                           source="daily",target="monthly",method="sum")
            # This diagnostic has no quality/measurement equivalence evidence.
            result=compare_native(reduced,mon.get(first),absolute_tolerance=0.)
            summary["diagnostics"].append({"comparison":"daily_to_monthly","month":month,
                "derived_mm":reduced.value,"native_mm":mon.get(first),"valid":reduced.valid,
                "expected":reduced.expected,**result})
    if Resolution.ANNUAL in datasets:
        annual=datasets[Resolution.ANNUAL].data
        native=float(annual["rr"].iloc[0]) if len(annual)==1 and pd.notna(annual["rr"].iloc[0]) else None
        for source in (Resolution.DAILY,Resolution.MONTHLY):
            if source not in datasets:
                continue
            reduced=derive(records(datasets[source].data,source,"rr",dry_day_code_verified=dry_day_code_verified),start=a,stop=b,
                           source=source.value,target="annual",method="sum")
            result=compare_native(reduced,native,absolute_tolerance=0.)
            summary["diagnostics"].append({"comparison":source.value+"_to_annual",
                "derived_mm":reduced.value,"native_mm":native,"valid":reduced.valid,
                "expected":reduced.expected,**result})
    write_json(out/"summary.json",summary)
    print(json.dumps(summary,ensure_ascii=False,indent=2))
    return not summary["errors"]


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--out",type=Path,default=Path("artifacts/r234cq-census"))
    parser.add_argument("--station",default="105")
    parser.add_argument("--year",type=int,default=2024)
    args=parser.parse_args()
    raise SystemExit(0 if run(args.out,args.station,args.year) else 1)
