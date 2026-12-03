"""Acquire official metadata evidence without guessing statistical mappings.

Run from tools/climate_analyzer:
    python -m epw_climate_analyzer.calendar_census_cli --out artifacts/r234cq/census
"""
import argparse
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path

from . import geosphere as geo
from .calendar_parameter_census import parameter_census, candidate_correspondences


RESOURCES=("klima-v2-1d","klima-v2-1m","klima-v2-1y")


def write_json(path,value):
    path.write_text(json.dumps(value,ensure_ascii=False,indent=2,allow_nan=False)+"\n",encoding="utf-8")


def run(out):
    out.mkdir(parents=True,exist_ok=True)
    receipts=[]
    censuses=[]
    for resource in RESOURCES:
        url=f"{geo.GEOSPHERE_API_BASE}/station/historical/{resource}/metadata"
        receipt={"resource":resource,"source":url,"retrieved_at_utc":datetime.now(timezone.utc).isoformat()}
        def capture(url,params,payload):
            (out/f"{resource}.raw.json").write_bytes(payload)
            receipt["raw_sha256"]=sha256(payload).hexdigest()
            receipt["raw_bytes"]=len(payload)
        try:
            metadata=geo._bounded_get_json(url,response_capture=capture)
            rows=parameter_census(resource,metadata)
            stations=geo.parse_stations(metadata)
            write_json(out/f"{resource}.parameters.json",rows)
            receipt.update(status="PASS",parameters=len(rows),
                           physical_parameters=sum(not r["is_quality_flag"] for r in rows),
                           flags=sum(r["is_quality_flag"] for r in rows),
                           stations=len(stations),admitted_aggregation_rules=0)
            censuses.append(rows)
        except Exception as exc:
            receipt.update(status="FAIL",error=f"{type(exc).__name__}: {exc}")
        receipts.append(receipt)
        write_json(out/"receipts.json",receipts)
    write_json(out/"review_candidates.json",candidate_correspondences(censuses))
    if any(r["status"]!="PASS" for r in receipts):
        raise SystemExit("Metadata census incomplete; inspect retained evidence")


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--out",type=Path,required=True)
    run(parser.parse_args().out)


if __name__=="__main__":
    main()
