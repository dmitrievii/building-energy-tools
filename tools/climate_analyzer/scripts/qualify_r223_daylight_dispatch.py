"""Controlled CPU-dispatch qualification for the shared daylight equation."""
import argparse
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import warnings

STAGES=("phase","sin","declination","tan_declination","argument","acos","hours")

def capture():
    import numpy as np
    from numpy._core import _multiarray_umath as cpu
    from epw_climate_analyzer.daylight import daylight_duration_hours,_daylight_scalar
    n=np.arange(1.,366.)
    lat=math.radians(47.0707)
    phase=2.*np.pi*(284.+n)/365.
    sine=np.sin(phase);decl=np.deg2rad(23.45)*sine
    tangent=np.tan(decl);argument=-np.tan(lat)*tangent
    arc=np.arccos(argument);hours=24./np.pi*arc
    scalar=np.asarray([_daylight_scalar(math.tan(lat),float(day)) for day in n])
    actual=daylight_duration_hours(47.0707,n)
    np.testing.assert_array_equal(actual,scalar[:,-1])
    return {"numpy":np.__version__,"features":sorted(k for k,v in cpu.__cpu_features__.items() if v),
            "legacy":dict(zip(STAGES,[v.tolist() for v in (phase,sine,decl,tangent,argument,arc,hours)])),
            "scalar":dict(zip(STAGES,scalar.T.tolist())),
            "latitudes":{str(v):daylight_duration_hours(v,n).tolist() for v in (-90.,-75.,-47.,0.,47.0707,75.,90.)}}

def run(output):
    def child(env):
        return json.loads(subprocess.check_output([sys.executable,__file__,"--capture"],env=env,text=True))
    env=dict(os.environ);env.pop("NPY_DISABLE_CPU_FEATURES",None)
    a=child(env)
    # Restrict only reported active, optional x86 dispatch targets.
    optional=[v for v in a["features"] if v.startswith("AVX") or v in ("FMA3","F16C")]
    if optional:env["NPY_DISABLE_CPU_FEATURES"]=",".join(optional)
    b=child(env)
    def compare(x,y):
        return {key:{"different":sum(v!=w for v,w in zip(x[key],y[key])),
                     "max_abs_delta":max((abs(v-w) for v,w in zip(x[key],y[key])),default=0.)}
                for key in x}
    legacy=compare(a["legacy"],b["legacy"]);scalar=compare(a["scalar"],b["scalar"])
    latitudes=compare(a["latitudes"],b["latitudes"])
    result={"numpy":a["numpy"],"features_default":a["features"],"features_restricted":b["features"],
            "dispatch_changed":a["features"]!=b["features"],"legacy":legacy,
            "first_legacy_divergence":next((k for k in STAGES if legacy[k]["different"]),None),
            "scalar":scalar,"latitudes":latitudes,"tolerance":None}
    output.parent.mkdir(parents=True,exist_ok=True)
    output.write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps(result),flush=True)
    assert a["features"]!=b["features"],"No controlled CPU dispatch contrast"
    assert not any(v["different"] for v in (*scalar.values(),*latitudes.values())),result

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--capture",action="store_true");p.add_argument("--output",type=Path)
    a=p.parse_args()
    if a.capture:print(json.dumps(capture()))
    else:run(a.output)
