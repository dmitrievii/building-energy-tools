"""R2.47B: matched fresh-process cold/warm acquisition witness."""
import argparse
from datetime import date
import hashlib
import json
from pathlib import Path
from time import perf_counter
import traceback
import pandas as pd
from epw_climate_analyzer import measured_memory as mem
from epw_climate_analyzer.source_acquisition import source_scope,request_plan
from scripts.r247a_census import dates,live_plan,digest
from scripts.r247a_incidents import AcquisitionJournal,atomic_json,exception_chain
from scripts.r244b_performance_qualification import reading

def run(a):
    out=Path(a.out);out.mkdir(parents=True,exist_ok=True)
    first,last=dates(a.years) if a.years!=1 else (date(2024,1,1),date(2024,12,31))
    report={"schema":1,"provider":a.provider,"resolution":a.resolution,"years":a.years,"width":a.width,
            "phase":a.phase,"status":"RUNNING","operations":[],"initial":reading()}
    atomic_json(out/"report.json",report)
    journal=AcquisitionJournal(out/"acquisition.jsonl")
    try:
        assert report["initial"]["limit"]==1536*mem.MIB
        seed,sid,codes,available,fetch=live_plan(a.provider,a.resolution,a.width)
        plan=request_plan(mem.requested_rows(first,last,a.resolution),len(codes),provider=a.provider)
        report.update(seed=seed,station=sid,selected=list(codes),available=available,admission=plan)
        atomic_json(out/"report.json",report)
        t=perf_counter()
        with mem.operation("Measured download",plan["conservative_admission_bytes"]),source_scope(force=a.phase!="baseline") as scope,journal.capture(a.provider):
            ds=fetch(first,last,codes)
            mem.checkpoint("Measured dataset activation",mem.analysis_bytes(len(ds.data),len(ds.data.columns)))
            report["acquisition_seconds"]=perf_counter()-t
            report["transport"]=dict(scope["receipt"]) if scope is not None else None
            report.update(rows=len(ds.data),columns=list(ds.data.columns),dtypes=[str(x) for x in ds.data.dtypes],
                digest=digest(ds.data),observed=[str(ds.start),str(ds.end)],
                source_reference=ds.provenance.source_reference,
                capability=ds.data.attrs.get("capabilities"),diagnostics=ds.data.attrs.get("diagnostics"),
                coverage=[int(ds.data[c].count()) for c in ds.data])
        report["status"]="PASS"
    except mem.AdmissionError as exc:
        report.update(status="SAFE_REFUSAL",reason=str(exc))
    except Exception as exc:
        report.update(status="FAIL",error=repr(exc),exception_chain=exception_chain(exc),traceback=traceback.format_exc())
    finally:
        report["final"]=reading();report["acquisition_diagnostics"]=journal.summary()
        atomic_json(out/"report.json",report)
        print("R247B ACQUISITION "+json.dumps(report,default=str),flush=True)
    return report["status"]!="FAIL"

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--provider",required=True);p.add_argument("--resolution",required=True)
    p.add_argument("--years",type=int,required=True);p.add_argument("--width",required=True)
    p.add_argument("--phase",choices=["baseline","cold","warm"],required=True);p.add_argument("--out",required=True)
    raise SystemExit(0 if run(p.parse_args()) else 1)
