"""Focused F-Q5 audit and admission; prior technical evidence requires exact source reuse."""
import argparse
import csv
import hashlib
import json
import os
from collections import Counter,defaultdict
from pathlib import Path
from scripts.audit_r223_global import audit,ROOT
from scripts.r223_dynamic_review import render_dynamic_templates
from scripts.r223_final_admission import evaluate,source_fingerprint,queue,qualification_status,enforce_gate
from scripts.r223_verified_contracts import route_scope
from epw_climate_analyzer.i18n import SUPPORTED_LOCALES,get_translator

def write(path,value):
    path.write_text(json.dumps(value,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")

def collect(out):
    out.mkdir(parents=True,exist_ok=True)
    data=audit()
    adapter=data["adapter_wiring_review"]
    rows,remaining=adapter["verified"],adapter["unresolved_reasons"]
    write(out/"residual-ui-audit.json",data)
    write(out/"adapter-wiring-review.json",{"verified":rows,"unresolved_reasons":remaining,"scope":"Static wiring only; not linguistic quality, widget choices or runtime approval."})
    dynamic=render_dynamic_templates()
    write(out/"dynamic-template-rendering.json",dynamic)
    write(out/"widget-option-review.json",data["widget_review"])
    write(out/"verified-contract-review.json",data["verified_contract_review"])
    print("PASS exact reviewed contracts",len(data["verified_contract_review"]["ui"]),len(data["verified_contract_review"]["figure"]),flush=True)
    print("PASS dynamic template renderings",dynamic["render_count"],"keys",dynamic["distinct_keys"],flush=True)
    print("PASS finite widget option sites",len(data["verified_widget_sites"]),flush=True)
    print("PASS static adapter wiring",len(rows),"sites; remaining",remaining,flush=True)

def admission(out,audit_path,gate="release"):
    out.mkdir(parents=True,exist_ok=True)
    data=json.loads(audit_path.read_text(encoding="utf-8"))
    rp=ROOT/"docs/R223_FQ_review.json"
    review=json.loads(rp.read_text(encoding="utf-8")) if rp.exists() else {}
    curated=json.loads((ROOT/"docs/R223_FQ_catalogue_review.json").read_text(encoding="utf-8"))
    # Bind evidence to the focused workflow as well as previous source fingerprint.
    source=source_fingerprint()
    technical={k:os.environ.get("FQ_"+k.upper(),"missing") for k in ("report","browser","parity","domain")}
    if os.environ.get("FQ_BASELINE")!="success":technical["domain"]="baseline_not_verified"
    result=evaluate(data,review,technical,os.environ.get("GITHUB_SHA","unverified"),source,curated)
    result.update(qualification_status(result,gate))
    remaining=result["unresolved_items"]
    groups=defaultdict(list)
    for row in remaining:
        site=row["site"]
        groups[(row["group"],site.get("file","catalogue"),site.get("classification",site.get("kind","unclassified")))].append(row)
    summary=[{"group":g,"file":f,"classification":c,"count":len(rows)} for (g,f,c),rows in groups.items()]
    summary.sort(key=lambda x:(-x["count"],x["group"],x["file"]))
    write(out/"admission.json",result)
    write(out/"residual-priority.json",summary)
    write(out/"residual-route-scope.json",dict(Counter(route_scope(row["site"]) for row in remaining)))
    with (out/"residual-worklist.csv").open("w",encoding="utf-8-sig",newline="") as stream:
        writer=csv.DictWriter(stream,fieldnames=("id","group","file","function","line","classification","route_scope","expression","key","disposition","evidence"))
        writer.writeheader()
        for row in remaining:
            site=row["site"]
            writer.writerow({"id":row["id"],"group":row["group"],"file":site.get("file",""),"function":site.get("function",""),"line":site.get("line",""),"classification":site.get("classification",site.get("kind","")),"route_scope":route_scope(site),"expression":site.get("expression",""),"key":site.get("key",""),"disposition":"","evidence":""})
    print(json.dumps({k:v for k,v in result.items() if k!="unresolved_items"},ensure_ascii=False,indent=2),flush=True)
    print("Largest residual groups:",json.dumps(summary[:20],ensure_ascii=False),flush=True)
    enforce_gate(result)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("mode",choices=("collect","admission"))
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--audit",type=Path)
    p.add_argument("--gate",choices=("candidate","release"),default="release")
    a=p.parse_args()
    if a.mode=="collect":collect(a.out)
    else:admission(a.out,a.audit,a.gate)
