"""E7-Q2 first-divergence review: no rounding, no ignored physical fields."""
import argparse,base64,json,struct
from pathlib import Path

FIELDS=("arrays","figure","layout","interpretation")
MODES=("EN 16798-1 — standard applicability","EN 16798-1 — with research extrapolation")
LOCALES=("en","de","es","ru")

def load(p):return json.loads(p.read_text(encoding="utf-8"))

def first(a,b,path=""):
    if type(a)!=type(b):return {"path":path,"a":str(type(a)),"b":str(type(b))}
    if isinstance(a,dict):
        if set(a)!=set(b):return {"path":path,"keys_a":sorted(a),"keys_b":sorted(b)}
        if "bdata" in a and "bdata" in b and a.get("dtype")==b.get("dtype") and a.get("shape")==b.get("shape"):
            aa,bb=base64.b64decode(a["bdata"]),base64.b64decode(b["bdata"])
            if aa!=bb:
                dtype=a["dtype"];sizes={"f8":8,"f4":4,"i1":1,"u1":1,"i2":2,"u2":2,"i4":4,"u4":4,"i8":8,"u8":8}
                size=sizes.get(dtype,1);pos=next((i for i,(x,y) in enumerate(zip(aa,bb)) if x!=y),min(len(aa),len(bb)));i=pos//size
                result={"path":path,"dtype":dtype,"index":i,"byte_a":aa[i*size:(i+1)*size].hex(),"byte_b":bb[i*size:(i+1)*size].hex()}
                if dtype in ("f8","f4") and len(aa)>=size*(i+1) and len(bb)>=size*(i+1):
                    fmt="<d" if dtype=="f8" else "<f"
                    result.update(a=struct.unpack_from(fmt,aa,i*size)[0].hex(),b=struct.unpack_from(fmt,bb,i*size)[0].hex())
                return result
        for k in a:
            d=first(a[k],b[k],path+"."+k)
            if d:return d
    elif isinstance(a,list):
        if len(a)!=len(b):return {"path":path,"len_a":len(a),"len_b":len(b)}
        for i,(x,y) in enumerate(zip(a,b)):
            d=first(x,y,f"{path}[{i}]")
            if d:return d
    elif a!=b:return {"path":path,"a":a,"b":b}
    return None

def hashes(root,prefix,expected):
    a,b=[load(root/f"{prefix}-{i}"/"summary.json") for i in (0,1)]
    assert not a["failed"] and not b["failed"]
    assert len(a["cases"])==len(b["cases"])==expected and set(a["cases"])==set(b["cases"])
    return {k:[f for f in FIELDS if a["cases"][k][f]!=b["cases"][k][f]] for k in a["cases"] if a["cases"][k]!=b["cases"][k]}

def main(root,historical=False,integrated=False):
    if historical:
        diffs=hashes(root,"r223-hvac-browser",132)
        print("HISTORICAL FIELD DIFFERENCES",json.dumps(diffs,ensure_ascii=False),flush=True)
        assert len(diffs)==8 and all(any(k.endswith(m) for m in MODES) for k in diffs)
        (root/"historical-field-differences.json").write_text(json.dumps(diffs,ensure_ascii=False,indent=2))
        return
    prefix="r223-hvac-browser" if integrated else "r223-adaptive-browser"
    expected=132 if integrated else 8
    diffs=hashes(root,prefix,expected)
    print("CROSS RUNTIME FIELD DIFFERENCES",json.dumps(diffs,ensure_ascii=False),flush=True)
    records=[]
    for locale in LOCALES:
        for mode in MODES:
            name=locale+"-"+mode+"-trace.json"
            a,b=[load(root/f"{prefix}-{i}"/name) for i in (0,1)]
            sa,sb=a["source"],b["source"];changes={}
            for section in ("calculation","selection"):
                left,right=sa[section],sb[section]
                if left is None or right is None:
                    changes[section+"_availability"]={"a":left is not None,"b":right is not None}
                    continue
                for field in left:
                    d=first(left[field],right[field],section+"."+field)
                    if d:changes[section+"."+field]=d
            for field in ("figure","interpretation"):
                d=first(a[field],b[field],field)
                if d:changes[field]=d
            rec={"locale":locale,"mode":mode,"fields":diffs.get(locale+":"+mode,[]),"first_differences":changes}
            records.append(rec);print(json.dumps(rec,ensure_ascii=False),flush=True)
    (root/"adaptive-trace-comparison.json").write_text(json.dumps({"integrated":integrated,"expected_pairs":expected,"field_differences":diffs,"adaptive_traces":records},ensure_ascii=False,indent=2))
    assert not diffs,"Exact cross-runtime mismatch: "+str(list(diffs))
    # Missing upstream evidence is a diagnostic blocker even when output agrees.
    assert all(not r["first_differences"] for r in records),"Source/trace mismatch or incomplete upstream evidence"
    print(f"PASS {expected}/{expected} exact cross-runtime pairs; 8/8 adaptive upstream trace pairs")
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("root",type=Path);p.add_argument("--historical",action="store_true");p.add_argument("--integrated",action="store_true");a=p.parse_args();main(a.root,a.historical,a.integrated)
