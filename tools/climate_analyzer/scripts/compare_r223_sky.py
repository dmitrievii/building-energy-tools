"""Field-level daylight diagnostics; strict cross-runtime admission unchanged."""
import argparse
import json
import math
from pathlib import Path
from compare_r223_utci import numeric_values, differing_paths

def numbers(a,b):
    try:x,y=numeric_values(a),numeric_values(b)
    except (ValueError,TypeError,KeyError,OverflowError):return None
    if x is None or y is None:return None
    finite=[];mask=0;nonfinite=0
    for i,(v,w) in enumerate(zip(x,y)):
        if math.isfinite(v) and math.isfinite(w):
            if v!=w:finite.append((i,v,w))
        elif math.isfinite(v)!=math.isfinite(w):mask+=1
        elif not ((math.isnan(v) and math.isnan(w)) or v==w):nonfinite+=1
    return {"lengths":[len(x),len(y)],"different_finite":len(finite),
            "different_missing_or_finite_mask":mask,"different_nonfinite":nonfinite,
            "max_abs_delta":max((abs(v-w) for _,v,w in finite),default=0.),"first":finite[:5]}

def trace_diagnostics(a,b):
    result={"paths":differing_paths(a,b,limit=40),"traces":[]}
    da,db=a["figure"]["data"],b["figure"]["data"]
    result["trace_counts"]=[len(da),len(db)]
    for i,(x,y) in enumerate(zip(da,db)):
        fields={}
        for field in sorted(set(x)|set(y)):
            if x.get(field)==y.get(field):continue
            fields[field]={"paths":differing_paths(x.get(field),y.get(field),limit=8),
                           "numeric":numbers(x.get(field),y.get(field))}
        if fields:result["traces"].append({"index":i,"name":x.get("name"),"type":x.get("type"),"fields":fields})
    return result

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("root",type=Path);parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    a,b=[json.loads((args.root/f"r223-sky-browser-{i}/summary.json").read_text()) for i in (0,1)]
    assert not a["failed"] and not b["failed"]
    assert len(a["cases"])==len(b["cases"])==52 and set(a["cases"])==set(b["cases"])
    expected={k for k in a["cases"] if ":daylight-" in k}
    assert len(expected)==12 and set(a["daylightTraces"])==set(b["daylightTraces"])==expected
    mismatches={}
    for k in a["cases"]:
        if a["cases"][k]!=b["cases"][k]:
            fields=[f for f in a["cases"][k] if a["cases"][k][f]!=b["cases"][k].get(f)]
            mismatches[k]={"hash_fields":fields}
            if k in expected:mismatches[k]["raw"]=trace_diagnostics(a["daylightTraces"][k],b["daylightTraces"][k])
            print("DIFF",k,json.dumps(mismatches[k],ensure_ascii=False),flush=True)
    for k in sorted(expected):
        x,y=a["daylightTraces"][k],b["daylightTraces"][k]
        # Context differences are diagnostic; exact figure and interpretation
        # are independently checked in addition to the original hash contract.
        if x["figure"]!=y["figure"] or x["interpretation"]!=y["interpretation"]:
            mismatches.setdefault(k,{"hash_fields":[]})["raw"]=trace_diagnostics(x,y)
    result={"case_count":52,"exact":52-len(mismatches),"mismatches":mismatches,"tolerance":None}
    args.output.write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print("Exact mismatch count",len(mismatches),flush=True)
    assert not mismatches,list(mismatches)
    print("PASS 52/52 exact cross-runtime sky cases")
if __name__=="__main__":main()
