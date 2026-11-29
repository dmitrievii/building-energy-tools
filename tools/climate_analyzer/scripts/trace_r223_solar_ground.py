"""E3C-Q: diagnostic-only exact intermediate values from actual production calls.

No replacement arithmetic, rounded hashes, or production instrumentation.
A line event sees the results of the previous executed Python source line.
The raw array payload is deduplicated only for evidence storage.
"""
from __future__ import annotations
import argparse, hashlib, json, linecache, os, platform, sys
from pathlib import Path
import numpy as np
import pandas as pd
import pvlib
from threadpoolctl import threadpool_info
from epw_climate_analyzer.epw_parser import parse_epw
from epw_climate_analyzer.solar import add_solar_position,surface_irradiance_components
from epw_climate_analyzer.monthly_radiation import monthly_surface_irradiation
from epw_climate_analyzer.facade_orientation import orientation_period_components
from epw_climate_analyzer.ground_temperature import fit_annual_harmonic,monthly_ground_profile

SOURCE=("dry_bulb_temperature_c","global_horizontal_radiation_wh_m2","direct_normal_radiation_wh_m2","diffuse_horizontal_radiation_wh_m2")
ANGLES=("solar_apparent_zenith_deg","solar_elevation_deg","solar_azimuth_deg")
TARGETS={
    "epw_climate_analyzer.solar":{"add_solar_position_for_site","surface_irradiance_components","_resolved_albedo"},
    "epw_climate_analyzer.solar_spa_reproducibility":{"_scalar_atan2","_scalar_asin","_scalar_atan","_scalar_tan","_scalar_acos"},
    "pvlib.solarposition":{"get_solarposition","spa_python"},
    "pvlib.spa":{"solar_position_numpy","sum_mult_cos_add_mult","longitude_obliquity_nutation","heliocentric_longitude","heliocentric_latitude","heliocentric_radius_vector","geocentric_sun_right_ascension","geocentric_sun_declination","topocentric_elevation_angle_without_atmosphere","atmospheric_refraction_correction","topocentric_azimuth_angle"},
    "pvlib.irradiance":{"get_total_irradiance","aoi_projection","aoi","beam_component","poa_components","isotropic","get_ground_diffuse","get_sky_diffuse"},
    "pvlib.tools":{"cosd","sind"},
    "epw_climate_analyzer.ground_temperature":{"fit_annual_harmonic","_fixed_qr_lstsq","soil_diffusivity_m2_day","damping_depth_m","monthly_ground_profile"},
    "epw_climate_analyzer.monthly_radiation":{"_sum","monthly_surface_irradiation"},
    "epw_climate_analyzer.facade_orientation":{"orientation_period_components"},
    "epw_climate_analyzer.aggregations":{"period_total_series"},
}
class Evidence:
    def __init__(self):
        self.payload={};self.stages=[];self.scope="";self.calls={};self.frames={};self.primitive_calls={}
    def add(self,key,value):
        if isinstance(value,pd.DataFrame):
            for col in value.columns:
                self.add(key+"/"+str(col),value[col])
            return
        if isinstance(value,dict):
            for k,v in sorted(value.items(),key=lambda x:str(x[0])):
                self.add(key+"/"+str(k),v)
            return
        if isinstance(value,(tuple,list)) and value and any(isinstance(v,(np.ndarray,pd.Series,pd.DataFrame)) for v in value):
            for i,v in enumerate(value):self.add(key+"/"+str(i),v)
            return
        if not isinstance(value,(int,float,bool,np.generic,np.ndarray,pd.Series,list,tuple)):return
        try:a=np.asarray(value)
        except (ValueError,TypeError):return
        if a.dtype.kind not in "biuf" or a.size==0 or a.size>250000:return
        a=np.ascontiguousarray(a.astype(a.dtype.newbyteorder("<"),copy=False))
        digest=hashlib.sha256(str(a.dtype).encode()+str(a.shape).encode()+a.tobytes()).hexdigest()
        if digest not in self.payload:self.payload[digest]=a.copy()
        self.stages.append({"stage":self.scope+"/"+key,"digest":digest,"shape":list(a.shape),"dtype":str(a.dtype)})
    def trace(self,frame,event,arg):
        if event!="call":return None
        mod=frame.f_globals.get("__name__","");name=frame.f_code.co_name
        if name not in TARGETS.get(mod,()):return None
        ident=mod+"."+name
        count=self.calls.get(ident,0);self.calls[ident]=count+1
        self.frames[id(frame)]=(ident+"#"+str(count),None)
        return self.local
    def local(self,frame,event,arg):
        ident,previous=self.frames[id(frame)]
        if event in ("line","return") and previous is not None:
            code=linecache.getline(frame.f_code.co_filename,previous).strip()
            # Stable per-line occurrence and local-name order; do not skip
            # equal stages based on their values (would mask divergent paths).
            prefix=ident+":"+str(previous)+":"+code
            for key,val in sorted(frame.f_locals.items()):
                if key.startswith("_") or key in ("df","data","result","columns","self","args","kwargs"):continue
                if isinstance(val,pd.DataFrame):continue
                # pvlib v0.15.2 allocates this scratch buffer before the
                # nutation routine assigns both rows. It is not a calculated
                # numerical state at the allocation line or during that call.
                if frame.f_code.co_name=="solar_position_numpy" and key=="l_o_nutation" and "np.empty(" in code:continue
                if frame.f_code.co_name=="longitude_obliquity_nutation" and key=="out" and event!="return":continue
                self.add(prefix+"/"+key,val)
        if event=="line":self.frames[id(frame)]=(ident,frame.f_lineno)
        elif event=="return":
            self.add(ident+"/return",arg)
            del self.frames[id(frame)]
        return self.local
    def run(self,scope,fn,*args,**kw):
        self.scope=scope
        # A local module proxy observes actual ufunc operands and results.
        # It invokes the original NumPy operation unchanged. No global
        # NumPy dispatch or application function is modified.
        modules=(pvlib.spa,pvlib.tools,pvlib.irradiance)
        originals=[m.np for m in modules]
        for m in modules:m.np=UfuncProbe(self,m.__name__)
        sys.settrace(self.trace)
        try:value=fn(*args,**kw)
        finally:
            sys.settrace(None)
            for m,original in zip(modules,originals):m.np=original
        return value

class UfuncProbe:
    names=frozenset(("sin","cos","tan","arcsin","arccos","arctan","arctan2","exp","sqrt","rad2deg","deg2rad","radians","degrees"))
    def __init__(self,evidence,module):
        self.e=evidence;self.module=module
    def __getattr__(self,name):
        actual=getattr(np,name)
        if name not in self.names:return actual
        def call(*args,**kwargs):
            frame=sys._getframe(1)
            key=self.module+"."+frame.f_code.co_name+":"+str(frame.f_lineno)+":numpy."+name
            count=self.e.primitive_calls.get(key,0);self.e.primitive_calls[key]=count+1
            key="primitive/"+key+"#"+str(count)
            for i,arg in enumerate(args):self.e.add(key+"/input"+str(i),arg)
            result=actual(*args,**kwargs)
            self.e.add(key+"/result",result)
            return result
        return call

def assert_unchanged(left,right,columns):
    for c in columns:
        a=np.ascontiguousarray(left[c].to_numpy(dtype=float))
        b=np.ascontiguousarray(right[c].to_numpy(dtype=float))
        assert a.shape==b.shape and a.tobytes()==b.tobytes(),("Probe changed production output",c)

def main(out,source):
    out.mkdir(parents=True,exist_ok=True)
    e=Evidence()
    epw=parse_epw(source)
    raw=epw.data
    e.scope="source"
    e.add("index_ns",raw.index.asi8)
    for c in SOURCE:e.add(c,raw[c])
    df=e.run("solar_position",add_solar_position,raw,epw.location)
    assert_unchanged(df,add_solar_position(raw,epw.location),ANGLES)
    for c in ANGLES:e.add("output/"+c,df[c])
    for tilt,az in ((0.,0.),(35.,120.),(90.,180.),(90.,270.)):
        poa=e.run("poa/"+str(tilt)+"/"+str(az),surface_irradiance_components,df,tilt,az)
        assert_unchanged(poa,surface_irradiance_components(df,tilt,az),poa.columns)
        e.add("output",poa)
        parts=poa[["poa_direct_wh_m2","poa_sky_diffuse_wh_m2","poa_ground_diffuse_wh_m2"]].sum(axis=1,min_count=3)
        np.testing.assert_allclose(parts,poa["poa_global_wh_m2"],rtol=0,atol=1e-10,equal_nan=True)
    table=e.run("monthly",monthly_surface_irradiation,df,[("South",180.)],90.,["Total POA","Direct","Sky diffuse","Ground-reflected"])
    e.add("output",table)
    orient,flat=e.run("facade",orientation_period_components,df,tilt_deg=90.)
    e.add("output",orient);e.add("flat",flat)
    harmonic=e.run("ground_fit",fit_annual_harmonic,raw["dry_bulb_temperature_c"])
    e.add("output",list(vars(harmonic).values()))
    profile=e.run("ground_profile",monthly_ground_profile,harmonic,np.arange(61,dtype=float)*.25)
    e.add("output",profile)
    assert e.stages and any("fit_annual_harmonic" in s["stage"] for s in e.stages)
    assert any("aoi_projection" in s["stage"] for s in e.stages)
    for primitive,count in (("_scalar_atan2",4),("_scalar_asin",2),("_scalar_atan",1),("_scalar_tan",4)):
        assert sum(s["stage"].endswith("/return") and primitive+"#" in s["stage"] for s in e.stages)==count,(primitive,"Missing scoped SPA trigonometric evaluations")
    assert sum(s["stage"].endswith("/return") and "_scalar_acos#" in s["stage"] for s in e.stages)>=5,"Missing scoped POA arccos evidence"
    from numpy._core import _multiarray_umath as m
    metadata={"source_sha256":hashlib.sha256(source.read_bytes()).hexdigest(),"records":len(df),
        "python":platform.python_version(),"numpy":np.__version__,"pandas":pd.__version__,"pvlib":pvlib.__version__,
        "cpu":Path("/proc/cpuinfo").read_text().split("model name",1)[-1].splitlines()[0].strip(),
        "features":m.__cpu_features__,"baseline":m.__cpu_baseline__,"dispatch":m.__cpu_dispatch__,
        "disabled":os.getenv("NPY_DISABLE_CPU_FEATURES",""),"blas":threadpool_info()}
    (out/"trace.json").write_text(json.dumps({"metadata":metadata,"stages":e.stages},indent=2),encoding="utf-8")
    np.savez_compressed(out/"arrays.npz",**e.payload)
    print("RECORDED",len(e.stages),"ordered stages,",len(e.payload),"unique raw arrays",flush=True)
    print(json.dumps(metadata,sort_keys=True),flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--out",type=Path,required=True);p.add_argument("--source",type=Path,required=True)
    a=p.parse_args();main(a.out,a.source)
