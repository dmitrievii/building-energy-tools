"""R11 isolated measurement. Run from tool root; no production process mutations."""
from __future__ import annotations
import argparse
import gc
import hashlib
import json
import subprocess
import sys
import time
import tempfile
from copy import deepcopy
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
BASELINE="2d6c9631e93978c090c22d89973f4d18b045f9f2"

def snapshot():
    from epw_climate_analyzer.startup_runtime import _sample
    from collections import Counter
    names=tuple(sys.modules)
    groups=Counter(".".join(n.split(".")[:2]) for n in names if n.startswith("plotly."))
    cache_module=sys.modules.get("plotly.validator_cache")
    cache=getattr(getattr(cache_module,"ValidatorCache",None),"_cache",None)
    return {**_sample(),"plotly_groups":dict(groups),
            "plotly_validator_cache_entries":len(cache) if isinstance(cache,dict) else None,
            "numba_modules":sum(n=="numba" or n.startswith("numba.") for n in names)}

def run_worker(variant,figure_dir=None):
    from epw_climate_analyzer import p66_memory as mem
    from epw_climate_analyzer import chart_presentation as present
    rows=[]; hashes={}
    def phase(name,fn):
        before=snapshot();start=time.perf_counter()
        value=fn()
        rows.append({"phase":name,"before":before,"after":snapshot(),"seconds":time.perf_counter()-start})
        return value
    def reclaim():
        gc.collect();mem._trim_allocator()
    def imports():
        import numpy,pandas,plotly.graph_objects,plotly.express,plotly.io
    phase("numpy pandas plotly imports",imports)
    from importlib import import_module
    phase("scipy import",lambda:import_module("scipy.interpolate"))
    phase("pvlib import",lambda:import_module("pvlib"))
    phase("psychrolib SI import",lambda:import_module("epw_climate_analyzer.psychrometrics"))
    import numpy as np
    import pandas as pd
    import plotly.graph_objects as go
    import plotly.io as pio
    from epw_climate_analyzer.psychrometrics import add_psychrometric_properties
    df=pd.DataFrame({"dry_bulb_temperature_c":np.linspace(-15,35,8760),
                     "relative_humidity_pct":np.linspace(30,90,8760),
                     "atmospheric_station_pressure_pa":101325.})
    science_hashes=[]
    for i in range(2):
        derived=phase("psychrometric derivation "+str(i+1),lambda:add_psychrometric_properties(df))
        columns=["humidity_ratio_kg_kg","moist_air_enthalpy_kj_kg","wet_bulb_temperature_c"]
        values=derived[columns].to_numpy(dtype="<f8")
        if not np.isfinite(values).all():raise ValueError("Nonfinite derived psychrometric output")
        science_hashes.append(hashlib.sha256(values.tobytes()).hexdigest())
        del derived,values
        phase("psychrometric reclaim "+str(i+1),reclaim)
    if variant=="R10":
        # Load exact frozen implementation in this isolated process, retaining
        # relative imports. Never monkeypatch the running production module.
        source=subprocess.check_output(["git","show",BASELINE+":tools/climate_analyzer/epw_climate_analyzer/chart_presentation.py"],cwd=ROOT)
        exec(compile(source,"<frozen R10 chart presentation>","exec"),present.__dict__)
    settings=present.settings_from_state({})
    alternate=present.settings_from_state({"chart_presentation_show_grid":False,
                                           "chart_presentation_north_rotation":35,
                                           "chart_presentation_axis_title":"Hour",
                                           "chart_presentation_axis_min":10.,
                                           "chart_presentation_axis_max":8000.})
    def cases():
        x=np.arange(8760)
        return [
            ("line",lambda:go.Figure(go.Scatter(x=x,y=np.sin(x/200))).update_layout(xaxis_title="Hour")),
            ("box",lambda:go.Figure(go.Box(y=np.sin(x/200)))),
            ("histogram",lambda:go.Figure(go.Histogram(x=np.sin(x/200)))),
            ("heatmap",lambda:go.Figure(go.Heatmap(z=np.arange(288).reshape(12,24),coloraxis="coloraxis"))),
            ("polar",lambda:go.Figure(go.Barpolar(r=[1,4,3,2],theta=[0,90,180,270])).update_layout(meta={"compass_polar":True})),
            ("surface",lambda:go.Figure(go.Surface(z=np.arange(100).reshape(10,10)))),
            ("scatter3d",lambda:go.Figure(go.Scatter3d(x=[1,2],y=[2,3],z=[3,4]))),
        ]
    for repeat in range(2):
        for name,build in cases():
            key=f"{repeat+1}:{name}"
            fig=phase(key+" build",build)
            phase(key+" presentation",lambda:present.apply_chart_presentation(fig,settings if repeat==0 else alternate))
            payload=phase(key+" validated JSON",lambda:pio.to_json(fig,validate=True,remove_uids=True))
            canonical=json.dumps(json.loads(payload),sort_keys=True,separators=(",",":"))
            hashes[key]=hashlib.sha256(canonical.encode()).hexdigest()
            if figure_dir is not None:
                # Persist separately, not in the measured worker's retained heap.
                (Path(figure_dir)/key.replace(":","-")).write_text(canonical,encoding="utf-8")
            del fig,payload,canonical
            phase(key+" reclaim",reclaim)
    return {"variant":variant,"baseline":BASELINE,"samples":rows,"figure_hashes":hashes,"science_hashes":science_hashes,"final":snapshot()}

def differences(a,b,path=()):
    if isinstance(a,dict) and isinstance(b,dict):
        for k in sorted(a.keys()|b.keys()):
            if k not in a:yield {"path":list(path+(k,)),"kind":"added","new":b[k]}
            elif k not in b:yield {"path":list(path+(k,)),"kind":"removed","old":a[k]}
            else:yield from differences(a[k],b[k],path+(k,))
    elif isinstance(a,list) and isinstance(b,list) and len(a)==len(b):
        for i,(x,y) in enumerate(zip(a,b)):
            yield from differences(x,y,path+(i,))
    elif a!=b:
        yield {"path":list(path),"kind":"changed","old":a,"new":b}

def reconcile(name,old,current):
    """Exact historical reference plus the specifically approved upright
    3D camera and removal of the obsolete global axis-range policy on
    precisely the alternate line fixture. No general property exclusions.

    The legacy seven fixtures have no calendar coordinates or explicit
    heatmap color domain; their other properties must remain identical.
    Unexpected differences fail with their exact property paths.
    """
    expected=deepcopy(old)
    if name.split(":")[1] in ("surface","scatter3d"):
        scene=expected["layout"].setdefault("scene",{})
        scene["dragmode"]="turntable"
        scene.setdefault("camera",{})["up"]={"x":0,"y":0,"z":1}
    # The second historical line fixture explicitly set the old GLOBAL
    # axis range. R2.20 scopes manual ranges to a chart identity instead.
    # Require exactly the original known input and exactly its removal,
    # never ignore arbitrary axis changes.
    policy_valid=True
    if name=="2:line":
        axis=expected.get("layout",{}).get("xaxis",{})
        policy_valid=(axis.get("title",{}).get("text")=="Hour" and
                      axis.get("range")==[10.0,8000.0] and axis.get("autorange") is False)
        if policy_valid:
            del axis["range"];del axis["autorange"]
    changes=list(differences(old,current))
    unexpected=list(differences(expected,current))
    return {"case":name,"exact_historical_json":not changes,"qualified":policy_valid and not unexpected,"historical_input_policy_valid":policy_valid,
            "changes":changes,"unexpected":unexpected}

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--worker",choices=("R10","R11"))
    p.add_argument("--output",default="artifacts/mem-perf-r11/library_profile.json")
    p.add_argument("--repetitions",type=int,default=3)
    p.add_argument("--figure-dir")
    args=p.parse_args()
    if args.worker:
        print(json.dumps(run_worker(args.worker,args.figure_dir)));return
    output=Path(args.output);output.parent.mkdir(parents=True,exist_ok=True)
    trials=[]
    with tempfile.TemporaryDirectory(prefix="r11-figures-") as root:
        for i in range(args.repetitions):
            for variant in (("R10","R11") if i%2==0 else ("R11","R10")):
                folder=Path(root)/f"{i}-{variant}"
                folder.mkdir()
                raw=subprocess.check_output([sys.executable,__file__,"--worker",variant,"--figure-dir",str(folder)],cwd=ROOT,text=True,timeout=240)
                trials.append(json.loads(raw.splitlines()[-1]))
        reference=trials[0]["figure_hashes"]
        parity=all(t["figure_hashes"]==reference for t in trials)
        reproducible=all(t["figure_hashes"]==next(r["figure_hashes"] for r in trials if r["variant"]==t["variant"]) for t in trials)
        reconciled=[]
        for key in sorted(reference):
            file=key.replace(":","-")
            old=json.loads((Path(root)/"0-R10"/file).read_text())
            current=json.loads((Path(root)/"0-R11"/file).read_text())
            reconciled.append(reconcile(key,old,current))
        qualified=reproducible and all(r["qualified"] for r in reconciled)
    science=all(h==trials[0]["science_hashes"][0] for t in trials for h in t["science_hashes"])
    from statistics import median
    summary={}
    for variant in ("R10","R11"):
        selected=[t for t in trials if t["variant"]==variant]
        summary[variant]={"median_final_anonymous_bytes":median(t["final"]["process_anon"] for t in selected),
                          "median_presentation_seconds":median(sum(s["seconds"] for s in t["samples"] if s["phase"].endswith(" presentation")) for t in selected),
                          "median_validator_modules":median(t["final"]["plotly_groups"].get("plotly.validators",0) for t in selected)}
    output.write_text(json.dumps({"schema":"MEM-PERF-R11","trials":trials,"exact_figure_json_parity":parity,
                                  "exact_psychrometric_parity":science,"summary":summary,
                                  "qualified_figure_property_parity":qualified,"within_variant_reproducibility":reproducible,
                                  "figure_reconciliation":reconciled,
                                  "scope":"isolated sequential synthetic chart-family trials; RSS deltas include native allocations and imports, not per-module ownership"},indent=2))
    print("Exact historical figure JSON parity:",parity)
    print("Qualified figure property parity:",qualified)
    for r in reconciled:
        print("R11 PROPERTY "+json.dumps(r,sort_keys=True))
    print("Psychrometric parity:",science)
    print(json.dumps(summary,indent=2))
    if not qualified or not science:raise SystemExit(1)
if __name__=="__main__":main()
