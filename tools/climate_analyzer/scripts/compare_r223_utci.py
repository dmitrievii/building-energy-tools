"""Exact UTCI browser comparison with field-level diagnosis; no tolerance masking."""
import argparse
import base64
import json
import math
import struct
from pathlib import Path

def differing_paths(a,b,path="",limit=12):
    if a==b:return []
    if isinstance(a,dict) and isinstance(b,dict):
        result=[]
        for k in sorted(set(a)|set(b)):
            result.extend(differing_paths(a.get(k),b.get(k),path+"."+str(k),limit))
            if len(result)>=limit:break
        return result[:limit]
    if isinstance(a,list) and isinstance(b,list) and len(a)==len(b):
        result=[]
        for i,(x,y) in enumerate(zip(a,b)):
            result.extend(differing_paths(x,y,path+f"[{i}]",limit))
            if len(result)>=limit:break
        return result[:limit]
    return [path]

def numeric_values(value):
    if isinstance(value,dict) and "bdata" in value:
        dtype=value["dtype"]; fmt={"f8":"d","f4":"f","i1":"b","u1":"B","i2":"h","u2":"H","i4":"i","u4":"I","i8":"q","u8":"Q"}.get(dtype.lstrip("<>="))
        if not fmt:return None
        return [v[0] for v in struct.iter_unpack((">" if dtype.startswith(">") else "<")+fmt,base64.b64decode(value["bdata"]))]
    if isinstance(value,list):
        out=[]
        for v in value:
            if isinstance(v,list):out.extend(numeric_values(v))
            elif v is None:out.append(float("nan"))
            else:out.append(float(v))
        return out
    return None

def diagnostics(a,b):
    if a==b:return {"equal":True}
    result={"equal":False,"paths":differing_paths(a,b)}
    for field in ("x","y","z","customdata"):
        x=a["figure"]["data"][0].get(field);y=b["figure"]["data"][0].get(field)
        xx,yy=numeric_values(x),numeric_values(y)
        if xx is None or yy is None:continue
        mismatches=[];missing=0
        for i,(v,w) in enumerate(zip(xx,yy)):
            if math.isnan(v) and math.isnan(w):continue
            if math.isnan(v) or math.isnan(w):missing+=1
            elif v!=w:mismatches.append((i,v,w))
        result[field]={"exact_serialization":x==y,"lengths":[len(xx),len(yy)],"different_finite":len(mismatches),"different_missing":missing,
                       "max_abs_delta":max((abs(v-w) for _,v,w in mismatches),default=0.0),"first":mismatches[:3]}
    return result

def main():
    p=argparse.ArgumentParser()
    p.add_argument("root",type=Path)
    p.add_argument("--diagnostic-only",action="store_true")
    p.add_argument("--require-traces",action="store_true")
    args=p.parse_args()
    a,b=[json.loads((args.root/f"r223-utci-browser-{i}/summary.json").read_text()) for i in (0,1)]
    assert not a["failed"] and not b["failed"]
    assert len(a["cases"])==len(b["cases"])==72
    assert set(a["cases"])==set(b["cases"])
    mismatched=[]
    for k in a["cases"]:
        if a["cases"][k]!=b["cases"][k]:
            fields=[f for f in a["cases"][k] if a["cases"][k][f]!=b["cases"][k].get(f)]
            print("DIFF",k,fields,flush=True)
            mismatched.append(k)
    traces_a=a.get("sensitivityTraces",{});traces_b=b.get("sensitivityTraces",{})
    if args.require_traces:
        expected={k for k in a["cases"] if ":sensitivity-" in k}
        assert len(expected)==12 and set(traces_a)==set(traces_b)==expected
    for k in traces_a:
        assert k in traces_b
        d=diagnostics(traces_a[k],traces_b[k])
        if not d["equal"]:
            print("TRACE DIFF",k,json.dumps(d,ensure_ascii=False),flush=True)
            if k not in mismatched:mismatched.append(k)
    print("Exact mismatch count",len(mismatched),flush=True)
    if args.diagnostic_only:
        print("Historical diagnosis only; not a qualification PASS")
    else:
        assert not mismatched,mismatched
        print("PASS 72/72 exact cross-runtime UTCI cases; raw sensitivity values verified")
if __name__=="__main__":main()
