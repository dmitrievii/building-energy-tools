"""Compare exact operation evidence, without rounding away discrepancies."""
import argparse,json
from pathlib import Path
from itertools import zip_longest
import numpy as np

def load(path):
    j=json.loads((path/"trace.json").read_text())
    return j,np.load(path/"arrays.npz",allow_pickle=False)

def first(left,right):
    a,av=left;b,bv=right
    for i,(x,y) in enumerate(zip_longest(a["stages"],b["stages"])):
        if x is None or y is None or x["stage"]!=y["stage"]:
            return {"index":i,"reason":"operation_path","left":x,"right":y}
        if x["digest"]==y["digest"]:continue
        row={"index":i,"stage":x["stage"],"left":x,"right":y}
        aa,bb=av[x["digest"]],bv[y["digest"]]
        if aa.shape==bb.shape and aa.dtype==bb.dtype:
            aa,bb=aa.reshape(-1),bb.reshape(-1)
            raw_a=aa.view(np.uint8).reshape(len(aa),aa.dtype.itemsize)
            raw_b=bb.view(np.uint8).reshape(len(bb),bb.dtype.itemsize)
            diff=np.flatnonzero(np.any(raw_a!=raw_b,axis=1))
            j=int(diff[0])
            row.update(first_flat_index=j,mismatched_values=len(diff),left_value=str(aa[j]),right_value=str(bb[j]),left_bits=raw_a[j].tobytes().hex(),right_bits=raw_b[j].tobytes().hex())
            if aa.dtype.kind=="f":
                valid=np.isfinite(aa)&np.isfinite(bb)
                row["max_abs_difference"]=float(np.max(np.abs(aa[valid]-bb[valid]))) if valid.any() else None
        return row
    return None

def main(root):
    paths={f"{h}/{m}":root/f"r223-solar-ground-{h}"/m for h in (0,1) for m in ("default","numpy-baseline","blas-baseline")}
    runs={k:load(p) for k,p in paths.items()}
    for key,(data,_) in runs.items():
        print(key,json.dumps(data["metadata"],sort_keys=True))
    def metadata(k):return runs[k][0]["metadata"]
    source_hashes={metadata(k)["source_sha256"] for k in runs}
    assert len(source_hashes)==1,"Input source bytes differ"
    for host in (0,1):
        a,b=metadata(f"{host}/default"),metadata(f"{host}/numpy-baseline")
        removed=sorted(k for k,v in a["features"].items() if v and not b["features"].get(k,False))
        assert removed,"No actual NumPy dispatch change on host "+str(host)
        print("Effective SIMD removal",host,removed)
        def blas(m):return [(x.get("prefix"),x.get("architecture"),x.get("num_threads")) for x in m["blas"] if x.get("internal_api")=="openblas"]
        c=metadata(f"{host}/blas-baseline")
        assert blas(a) and blas(c) and blas(a)!=blas(c),"No effective BLAS runtime change"
        print("Effective BLAS configuration",host,blas(a),blas(c))
    pairs=[("0/default","1/default")]
    for h in (0,1):
        pairs.extend([(f"{h}/default",f"{h}/numpy-baseline"),(f"{h}/default",f"{h}/blas-baseline")])
    pairs.extend([("0/numpy-baseline","1/numpy-baseline"),("0/blas-baseline","1/blas-baseline")])
    result=[]
    # Identify first divergence independently for each physical subsystem;
    # upstream solar geometry must not hide an independent ground fit issue.
    for a,b in pairs:
        for scope in ("source","solar_position","poa/","monthly","facade","ground_fit","ground_profile"):
            def select(key):
                j,arrays=runs[key]
                return {**j,"stages":[s for s in j["stages"] if s["stage"].startswith(scope)]},arrays
            aa,bb=select(a),select(b)
            assert aa[0]["stages"] and bb[0]["stages"],scope
            diff=first(aa,bb)
            row={"left":a,"right":b,"scope":scope,"exact":diff is None,"first_divergence":diff}
            result.append(row)
            print(("PASS " if diff is None else "DIVERGENCE ")+json.dumps(row,ensure_ascii=False),flush=True)
    (root/"operation-comparison.json").write_text(json.dumps(result,indent=2,ensure_ascii=False),encoding="utf-8")
    assert all(r["exact"] for r in result),"Exact operation evidence diverges; inspect first divergent stages"

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("root",type=Path);main(p.parse_args().root)
