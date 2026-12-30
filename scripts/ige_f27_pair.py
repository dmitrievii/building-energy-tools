"""Pair official Atlas realizations before aggregation; candidate only, not deployment."""
import hashlib
import json
from pathlib import Path
import sys
import numpy as np
import importlib.util
# Load the dependency-free tile operator without initializing the application engine.
spec=importlib.util.spec_from_file_location("f27_tiles",Path(__file__).resolve().parents[1]/"tools/climate_analyzer/epw_climate_analyzer/engine/f27_tiles.py")
tiles=importlib.util.module_from_spec(spec)
spec.loader.exec_module(tiles)
publish,point,PERIODS,grid,CoverageMissing=tiles.publish,tiles.point,tiles.PERIODS,tiles.grid,tiles.CoverageMissing
from ige_f27_reduce import PINS

ROOT=Path("atlas-reduced")
OUT=Path("atlas-candidate")
def sha(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()
def load(exp,window):
    root=ROOT/("atlas-climatology-"+exp)
    r=json.loads((root/"receipt.json").read_text())
    p=root/(window+".npz")
    if r["experiment"]!=exp or r["source_sha256"]!=PINS[exp] or r["version"]!="v2.0" or sha(p)!=r["outputs"][p.name]:
        raise ValueError("REDUCED_RECEIPT_MISMATCH")
    with np.load(p,allow_pickle=False) as z:
        a={k:z[k] for k in z.files}
    grid(a["lat"],a["lon"])
    keys=list(zip(*(a[k].tolist() for k in ("institution","model","variant","member_id"))))
    if len(set(keys))!=len(keys) or a["values"].shape!=(len(keys),12,len(a["lat"]),len(a["lon"])):
        raise ValueError("MEMBER_CENSUS")
    if np.isinf(a["values"]).any():
        raise ValueError("INVALID_CLIMATOLOGY")
    return a,keys
def main():
    hist,hkeys=load("historical","1995-2014")
    hindex={k:i for i,k in enumerate(hkeys)}
    report={}
    for exp in PINS:
        if exp=="historical": continue
        scenario=exp.replace("_","")
        for period,(a,b) in PERIODS.items():
            future,fkeys=load(exp,f"{a}-{b}")
            if not all(np.array_equal(hist[k],future[k]) for k in ("lat","lon")):
                raise ValueError("GRID_MISMATCH")
            matched=[(hindex[k],i,k) for i,k in enumerate(fkeys) if k in hindex]
            # Exclude only realizations with no complete paired cell anywhere.
            # Do not fill missing years or vary ensemble membership by cell.
            census=[(hi,fi,k,int((np.isfinite(hist["values"][hi]) & np.isfinite(future["values"][fi])).all(axis=0).sum())) for hi,fi,k in matched]
            excluded=[{"member":list(k),"complete_paired_cells":n,"reason":"no complete paired monthly climatology anywhere"} for hi,fi,k,n in census if n==0]
            print("PAIR_CENSUS",scenario,period,json.dumps([{"member":list(k),"complete_paired_cells":n} for hi,fi,k,n in census]),flush=True)
            pairs=[(hi,fi,k) for hi,fi,k,n in census if n>0]
            if not pairs: raise ValueError("NO_PAIRED_MEMBERS")
            models={}
            for hi,fi,k in pairs:
                models.setdefault((k[0],k[1]),[]).append(future["values"][fi]-hist["values"][hi])
            # Equal weight per model, equal weight per matched realization within model.
            # Strict complete-case across every admitted member and all 20 years.
            delta=np.mean([np.mean(v,axis=0) for v in models.values()],axis=0)
            provenance={"original_sha256":{"historical":PINS["historical"],scenario:PINS[exp]},
                        "dataset_version":"v2.0","license":"CC-BY-4.0","model":"CMIP6 paired model ensemble",
                        "member":"exact institution/model/variant/member_id intersection",
                        "paired_members":[list(k) for _,_,k in pairs],
                        "unmatched_future":[list(k) for k in fkeys if k not in hindex],
                        "excluded_incomplete_members":excluded,"model_count":len(models),"operator":"equal-year monthly mean; paired future minus historical; equal model weight; complete case",
                        "attribution":"Copernicus Climate Change Service (C3S), IFCA and Predictia"}
            pin,m=publish(OUT/"tiles",hist["lat"],hist["lon"],delta,scenario=scenario,period=period,provenance=provenance)
            if not m["complete_cells"]: raise ValueError("EMPTY_COVERAGE")
            checks={}
            for name,site in {"Graz Airport":(46.9806,15.44),"Vienna":(48.2082,16.3738),"Dubai":(25.2048,55.2708),"London":(51.5074,-0.1278),"Singapore":(1.3521,103.8198)}.items():
                try:
                    signal=point(site,scenario,period,OUT/"tiles",pin)
                except CoverageMissing:
                    checks[name]={"coverage":False}
                    continue
                y,x=signal["grid_cell"]
                iy=int(np.where(hist["lat"]==y)[0][0]); ix=int(np.where(hist["lon"]==x)[0][0])
                # Independent scalar aggregation of paired model anomalies.
                expected=np.array([sum(sum(float(future["values"][fi,mo,iy,ix])-float(hist["values"][hi,mo,iy,ix]) for hi,fi,k in pairs if (k[0],k[1])==model)/len(models[model]) for model in models)/len(models) for mo in range(12)])
                np.testing.assert_allclose(signal["delta_K"],expected,rtol=0,atol=1e-10)
                checks[name]={"coverage":True,"delta_K":signal["delta_K"],"grid_cell":signal["grid_cell"]}
            report[scenario+"/"+period]={"manifest_sha256":pin,"complete_cells":m["complete_cells"],"grid_cells":m["grid_cells"],"paired_members":len(pairs),"excluded_incomplete_members":excluded,"models":len(models),"checks":checks}
            print("PAIRED_CANDIDATE",scenario,period,json.dumps(report[scenario+"/"+period]),flush=True)
    (OUT/"qualification.json").write_text(json.dumps(report,indent=2,sort_keys=True))
    (OUT/"manifest-pins.json").write_text(json.dumps({k:v["manifest_sha256"] for k,v in report.items()},sort_keys=True))
if __name__=="__main__": main()
