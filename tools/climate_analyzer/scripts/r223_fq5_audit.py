"""Focused F-Q5 audit and admission; prior technical evidence requires exact source reuse."""
import argparse
import csv
import hashlib
import json
import os
from collections import Counter,defaultdict
from pathlib import Path
from scripts.audit_r223_global import audit,ROOT
from scripts.r223_adapter_review import verified_adapter_sites
from scripts.r223_final_admission import evaluate,source_fingerprint,queue
from epw_climate_analyzer.i18n import SUPPORTED_LOCALES,get_translator

def write(path,value):
    path.write_text(json.dumps(value,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")

def collect(out):
    out.mkdir(parents=True,exist_ok=True)
    data=audit()
    t={loc:get_translator(loc) for loc in SUPPORTED_LOCALES}
    rows,remaining=verified_adapter_sites(ROOT,data["coverage_inventory"],{loc:v.catalog for loc,v in t.items()},t["en"].schema)
    data["verified_settings_sites"]+=rows
    write(out/"residual-ui-audit.json",data)
    write(out/"adapter-wiring-review.json",{"verified":rows,"unresolved_reasons":remaining,"scope":"Static wiring only; not linguistic quality, widget choices or runtime approval."})
    print("PASS static adapter wiring",len(rows),"sites; remaining",remaining,flush=True)

def admission(out,audit_path):
    out.mkdir(parents=True,exist_ok=True)
    data=json.loads(audit_path.read_text(encoding="utf-8"))
    rp=ROOT/"docs/R223_FQ_review.json"
    review=json.loads(rp.read_text(encoding="utf-8")) if rp.exists() else {}
    curated=json.loads((ROOT/"docs/R223_FQ_catalogue_review.json").read_text(encoding="utf-8"))
    # Bind evidence to the focused workflow as well as previous source fingerprint.
    workflow=ROOT.parents[1]/".github/workflows/climate-analyzer-r223-fq5.yml"
    source=hashlib.sha256((source_fingerprint()+hashlib.sha256(workflow.read_bytes()).hexdigest()).encode()).hexdigest()
    technical={k:os.environ.get("FQ_"+k.upper(),"missing") for k in ("report","browser","parity","domain")}
    if os.environ.get("FQ_BASELINE")!="success":technical["domain"]="baseline_not_verified"
    result=evaluate(data,review,technical,os.environ.get("GITHUB_SHA","unverified"),source,curated)
    remaining=result["unresolved_items"]
    groups=defaultdict(list)
    for row in remaining:
        site=row["site"]
        groups[(row["group"],site.get("file","catalogue"),site.get("classification",site.get("kind","unclassified")))].append(row)
    summary=[{"group":g,"file":f,"classification":c,"count":len(rows)} for (g,f,c),rows in groups.items()]
    summary.sort(key=lambda x:(-x["count"],x["group"],x["file"]))
    write(out/"admission.json",result)
    write(out/"residual-priority.json",summary)
    with (out/"residual-worklist.csv").open("w",encoding="utf-8-sig",newline="") as stream:
        writer=csv.DictWriter(stream,fieldnames=("id","group","file","function","line","classification","expression","key","disposition","evidence"))
        writer.writeheader()
        for row in remaining:
            site=row["site"]
            writer.writerow({"id":row["id"],"group":row["group"],"file":site.get("file",""),"function":site.get("function",""),"line":site.get("line",""),"classification":site.get("classification",site.get("kind","")),"expression":site.get("expression",""),"key":site.get("key",""),"disposition":"","evidence":""})
    print(json.dumps({k:v for k,v in result.items() if k!="unresolved_items"},ensure_ascii=False,indent=2),flush=True)
    print("Largest residual groups:",json.dumps(summary[:20],ensure_ascii=False),flush=True)
    if not result["production_admitted"]:raise SystemExit("NOT ADMITTED: unresolved residual source/runtime evidence")

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("mode",choices=("collect","admission"))
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--audit",type=Path)
    a=p.parse_args()
    if a.mode=="collect":collect(a.out)
    else:admission(a.out,a.audit)
