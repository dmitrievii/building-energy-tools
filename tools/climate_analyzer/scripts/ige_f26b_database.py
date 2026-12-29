"""Offline production builder/catalogue publication; never fetch from the web."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from epw_climate_analyzer.engine import f26_database as db, f26_production as prod
from ige_f26a_database import write_json, read_index, request


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest="command",required=True)
    b=sub.add_parser("build-global-year")
    for x in ("source-directory","source-manifest","tiles","output"):
        b.add_argument("--"+x,type=Path,required=True)
    b.add_argument("--manifest-sha256",required=True)
    b.add_argument("--scenario",required=True); b.add_argument("--year",type=int,required=True)
    b.add_argument("--side",type=int,default=32)
    c=sub.add_parser("publish")
    c.add_argument("--tiles",type=Path,required=True)
    c.add_argument("--index",nargs=2,action="append",required=True,metavar=("PATH","SHA256"))
    q=sub.add_parser("coverage")
    q.add_argument("--tiles",type=Path,required=True); q.add_argument("--catalog-sha256",required=True)
    q.add_argument("--request",type=Path,required=True)
    s=sub.add_parser("estimate")
    args=parser.parse_args()
    if args.command=="build-global-year":
        raw=args.source_manifest.read_bytes()
        if sha256(raw).hexdigest()!=args.manifest_sha256: raise ValueError("F26B_SOURCE_MANIFEST_HASH")
        rows=prod.build_global_year(args.tiles,args.source_directory,json.loads(raw),args.scenario,args.year,side=args.side)
        print(write_json(args.output,{"schema":db.SCHEMA,"tiles":rows}))
    elif args.command=="publish":
        rows=[r for path,pin in args.index for r in read_index(path,pin)]
        print(prod.publish_catalog(args.tiles,rows))
    elif args.command=="coverage":
        req=request(args.request)
        try:
            rows=prod.select_receipts(args.tiles,args.catalog_sha256,req)
        except prod.CoverageMissing as exc:
            print(json.dumps({"complete":False,"reason":str(exc)})); sys.exit(2)
        print(json.dumps({"complete":True,"grid":list(db.request_grid(req)),"annual_tiles":len(rows)}))
    else:
        cells=600*1440; years=65+4*86; n=cells*years*365*9
        print(json.dumps({"cells":cells,"historical_years":65,"scenario_years":4*86,
            "unique_annual_variable_objects":years*9,"daily_values":n,
            "float64_uncompressed_bytes":n*8,"float32_source_payload_uncompressed_bytes":n*4,
            "note":"theoretical full domain; actual compressed archive and coverage require measurement"},indent=2))


if __name__=="__main__": main()
