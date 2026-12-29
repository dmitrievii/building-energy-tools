"""Offline database CLI. No implicit downloads or production source activation."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import statistics
import sys
import tempfile
import time

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from epw_climate_analyzer.engine import f26_database as db

ROOT=Path(__file__).resolve().parents[3]
PIN="2df672bc6cb2929ca4f59fb8eed061b46561849c0e716a7419d5c56d938b69bd"
GRAZ=ROOT/"research/ige_cmip6/f1_nex_graz_original_point_sources_20261029.zip"


def request(path):
    v=json.loads(Path(path).read_bytes())
    return db.SignalRequest(**{**v,"reference_window":tuple(v["reference_window"]),"future_window":tuple(v["future_window"])})


def write_json(path, data):
    path=Path(path); path.parent.mkdir(parents=True,exist_ok=True)
    raw=db.json_bytes(data)
    # Exclusive publication: never replace an existing evidence/index file.
    with path.open("xb") as f: f.write(raw)
    return sha256(raw).hexdigest()


def read_index(path, expected):
    b=Path(path).read_bytes()
    if sha256(b).hexdigest()!=expected: raise ValueError("F26_INDEX_HASH")
    obj=json.loads(b)
    if obj["schema"]!=db.SCHEMA: raise ValueError("F26_INDEX_SCHEMA")
    return obj["tiles"]


def benchmark(directory, repeats=5, real_replay=False):
    packet=GRAZ.read_bytes(); req=db.SignalRequest(47.0707,15.4395)
    t=time.perf_counter(); receipts,base,evidence=db.import_point_packet(directory,packet,PIN,req)
    build=time.perf_counter()-t
    f1_times=[]; tile_times=[]
    for _ in range(repeats):
        t=time.perf_counter(); signals,_=db.admit_nex_packet(packet,PIN,req); f1_times.append(time.perf_counter()-t)
        t=time.perf_counter(); actual,proof=db.query(directory,receipts,req); tile_times.append(time.perf_counter()-t)
        if actual!=signals or actual!=base: raise AssertionError("F26_SIGNAL_EQUIVALENCE")
    result=dict(status="EXACT_GRAZ_SIGNAL_EQUIVALENCE",source_sha256=PIN,grid=proof["grid"],
        annual_tiles=len(receipts),original_netcdf_subsets=len(req.jobs),daily_values=len(req.jobs)*365,
        packet_bytes=len(packet),tile_bytes=sum(r["bytes"] for r in receipts),
        build_seconds=build,repeats=repeats,retained_F1_seconds=f1_times,tile_query_seconds=tile_times,
        median_F1_seconds=statistics.median(f1_times),median_tile_seconds=statistics.median(tile_times),
        speedup=statistics.median(f1_times)/statistics.median(tile_times),
        timing_scope="local retained sources, warmed filesystem; no NASA network, no global performance claim",
        production_ready=False)
    if real_replay:
        # Qualify the actual retained application replay without altering production routing.
        from unittest.mock import patch
        import pandas as pd
        sys.path.insert(0,str(ROOT/"research/ige_cmip6"))
        from f1_replay_audit import replay_f1_example
        with patch("socket.socket.connect",side_effect=AssertionError("F26_OFFLINE_ONLY")):
            t=time.perf_counter(); original,original_audit=replay_f1_example(); result["F1_full_replay_seconds"]=time.perf_counter()-t
            def tile_admission(body,expected,requested):
                if expected!=PIN or sha256(body).hexdigest()!=PIN or requested!=req:
                    raise ValueError("F26_REPLAY_REQUEST_MISMATCH")
                # The original packet was fully admitted while building. Preserve F1 source
                # evidence and separately report the tile receipts actually queried.
                signal,tile_proof=db.query(directory,receipts,requested)
                if tile_proof["source_packet_sha256"]!=PIN: raise ValueError("F26_REPLAY_LINEAGE")
                return signal,evidence
            with patch("epw_climate_analyzer.future_selected.admit_nex_packet",side_effect=tile_admission):
                t=time.perf_counter(); tiled,tile_audit=replay_f1_example(); result["tile_full_replay_seconds"]=time.perf_counter()-t
            pd.testing.assert_frame_equal(original.dataset.data,tiled.dataset.data,check_exact=True)
            if original.files["climate.epw"]!=tiled.files["climate.epw"]:
                raise AssertionError("F26_EPW_NOT_BYTE_IDENTICAL")
        result["real_application_replay"]={"hours":len(tiled.dataset.data),
            "EPW_sha256":sha256(tiled.files["climate.epw"]).hexdigest(),
            "bitwise_same_EPW":True,"original_reference_comparison":tile_audit["output_comparison"],
            "annual_tile_sha256":proof["annual_tile_sha256"]}
    return result


def main():
    p=argparse.ArgumentParser(description=__doc__); sub=p.add_subparsers(dest="command",required=True)
    a=sub.add_parser("build-year")
    for x in ("source-directory","source-manifest","tiles","output"): a.add_argument("--"+x,required=True,type=Path)
    a.add_argument("--year",required=True,type=int); a.add_argument("--scenario",required=True)
    a.add_argument("--latitude-start",required=True,type=float); a.add_argument("--longitude-start",required=True,type=float)
    a.add_argument("--latitude-count",required=True,type=int); a.add_argument("--longitude-count",required=True,type=int)
    a=sub.add_parser("import-point")
    for x in ("packet","request","tiles","output"): a.add_argument("--"+x,required=True,type=Path)
    a.add_argument("--sha256",required=True)
    a=sub.add_parser("combine")
    a.add_argument("--index",action="append",nargs=2,metavar=("PATH","SHA256"),required=True)
    a.add_argument("--output",type=Path,required=True)
    a=sub.add_parser("query")
    for x in ("index","request","tiles","output"): a.add_argument("--"+x,required=True,type=Path)
    a.add_argument("--index-sha256",required=True)
    a=sub.add_parser("benchmark"); a.add_argument("--output",type=Path,required=True)
    a.add_argument("--repeats",type=int,default=5); a.add_argument("--real-replay",action="store_true")
    args=p.parse_args()
    if args.command=="build-year":
        if not 1<=args.latitude_count<=db.MAX_SIDE or not 1<=args.longitude_count<=db.MAX_SIDE: p.error("tile counts must be 1..32")
        rows=[db.ingest_netcdf(args.tiles,args.source_directory,json.loads(args.source_manifest.read_bytes()),
            args.scenario,args.year,[args.latitude_start+i*.25 for i in range(args.latitude_count)],
            [args.longitude_start+i*.25 for i in range(args.longitude_count)])]
    elif args.command=="import-point":
        rows,_,_=db.import_point_packet(args.tiles,args.packet.read_bytes(),args.sha256,request(args.request))
    elif args.command=="combine":
        rows=[r for path,checksum in args.index for r in read_index(path,checksum)]
    elif args.command=="query":
        signals,evidence=db.query(args.tiles,read_index(args.index,args.index_sha256),request(args.request))
        print(write_json(args.output,dict(signals=signals,evidence=evidence))); return
    else:
        if not 1<=args.repeats<=100: p.error("repeats must be 1..100")
        with tempfile.TemporaryDirectory() as d: report=benchmark(d,args.repeats,args.real_replay)
        print(json.dumps(report,indent=2)); print(write_json(args.output,report)); return
    print(write_json(args.output,dict(schema=db.SCHEMA,tiles=rows)))


if __name__=="__main__": main()
