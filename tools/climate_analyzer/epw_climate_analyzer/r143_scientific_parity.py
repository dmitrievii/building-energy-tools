"""Explicit test-only reproducible fingerprints of actual displayed and saved charts."""
import hashlib
import json

def _digest(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(",",":"),ensure_ascii=False,default=str).encode()).hexdigest()

CAPTURE_KEY="_r143_parity_last_capture"

def _row(figure,context,interpretation):
    graph=json.loads(figure)
    # Only transient Plotly trace UID is excluded by normal report serialization.
    # All scientific arrays, trace properties, full layout and context remain.
    traces=graph.get("data",[])
    arrays=[{k:v for k,v in trace.items() if k in ("x","y","z","r","theta","values","lat","lon","open","high","low","close")}
            for trace in traces]
    matrix=(graph.get("layout",{}).get("meta") or {}).get("comparison_reference_matrix")
    if matrix is not None:arrays.append({"reference_matrix":matrix})
    if not any(arrays):raise ValueError("No scientific coordinate arrays in registered figure")
    return {"arrays":_digest(arrays),"data":_digest(traces),"figure":_digest(graph),
            "layout":_digest(graph.get("layout",{})),
            "context":_digest(context),
            "context_fields":{str(k):_digest(v) for k,v in sorted(context.items())},
            "interpretation":_digest(str(interpretation or "")),
            "complete":_digest({"figure":graph,"context":context,"interpretation":str(interpretation or "")})}

def record_capture(state,fig,context,interpretation,button_key,items,item_id):
    """Fingerprint the exact callback source and the selected persisted record."""
    from plotly.io import to_json
    prior=_row(to_json(fig,validate=True,remove_uids=True),context,interpretation)
    matches=[item for item in items if item["id"]==item_id]
    if len(matches)!=1:raise AssertionError("Captured report ID missing or ambiguous")
    saved=_row(matches[0]["figure"],matches[0]["context"],matches[0]["interpretation"])
    state[CAPTURE_KEY]={"key":button_key,"before":prior,"saved":saved,
                        "count":len(items),"sequence":state.get(CAPTURE_KEY,{}).get("sequence",0)+1}



PSYCH_SOURCE_KEY="_ige_e2_psych_source_diagnostic"

def record_psych_inputs(state,df,pressure):
    """Test-only source and legacy-operation evidence at the actual chart boundary.

    The legacy arithmetic is reproduced for diagnosis, never used by the
    production chart. Raw values are retained only in explicitly enabled
    test sessions, never in the normal production path.
    """
    import numpy as np
    from .psychrometric_distribution import psychrometric_coordinates,psychrometric_axis_ranges
    from .aggregations import native_interval_hours
    columns=("dry_bulb_temperature_c","relative_humidity_pct","atmospheric_station_pressure_pa","saturation_vapor_pressure_pa","vapor_pressure_pa","humidity_ratio_kg_kg","humidity_ratio_g_kg","moist_air_enthalpy_kj_kg","specific_volume_m3_kg","moist_air_density_kg_m3","degree_of_saturation")
    fields={c:_digest(df[c].tolist()) for c in columns if c in df}
    def raw(values):
        return [float(v) if np.isfinite(v) else None for v in np.asarray(values,dtype=float)]
    source_values={c:raw(df[c]) for c in columns if c in df}
    # Replay former vector saturation on the actual admitted weather rows.
    from .psychrometric_consistency import _ashrae_saturation_pressure_pa
    t=np.asarray(df["dry_bulb_temperature_c"],dtype=float)
    rh=np.asarray(df["relative_humidity_pct"],dtype=float)/100.
    p=np.asarray(df["atmospheric_station_pressure_pa"],dtype=float)
    p=np.where(np.isfinite(p)&(p>=30000.)&(p<=120000.),p,float(pressure))
    valid=np.isfinite(t)&np.isfinite(rh)&(rh>=0.)&(rh<=1.)
    sat=np.full(len(t),np.nan)
    positions=np.flatnonzero(valid)
    for start in range(0,len(positions),8192):
        ix=positions[start:start+8192]
        sat[ix]=_ashrae_saturation_pressure_pa(t[ix])
    pv=rh*sat
    w=np.maximum(.621945*pv/(p-pv),1e-7)*1000.
    upstream_legacy={"saturation_vapor_pressure_pa":raw(sat),"vapor_pressure_pa":raw(pv),"humidity_ratio_g_kg":raw(w)}
    coords=psychrometric_coordinates(df,"T-d")
    (lo,hi),(bottom,top)=psychrometric_axis_ranges([df],"T-d")
    xe=np.linspace(lo,hi,141);ye=np.linspace(bottom,top,121)
    x=coords["x"].to_numpy(dtype=float);y=coords["y"].to_numpy(dtype=float)
    mass,_,_=np.histogram2d(x,y,bins=[xe,ye],weights=np.full(len(coords),native_interval_hours(df)))
    dx=float(xe[1]-xe[0]);dy=float(ye[1]-ye[0])
    scott=max(len(coords),2)**(-1./6.)
    stdx=max(float(np.nanstd(x,ddof=1)) if len(x)>1 else dx,dx)
    stdy=max(float(np.nanstd(y,ddof=1)) if len(y)>1 else dy,dy)
    sx=float(np.clip(stdx*scott/max(dx,1e-12),1.,7.))
    sy=float(np.clip(stdy*scott/max(dy,1e-12),1.,7.))
    def kernel(sigma):
        radius=max(2,int(np.ceil(3.*sigma)))
        grid=np.arange(-radius,radius+1,dtype=float)
        weights=np.exp(-.5*(grid/sigma)**2)
        return weights/float(weights.sum())
    kx,ky=kernel(sx),kernel(sy)
    px,py=len(kx)//2,len(ky)//2
    padded=np.pad(mass,((px,px),(0,0)),mode="constant")
    smooth_x=np.empty_like(mass)
    for j in range(mass.shape[1]):smooth_x[:,j]=np.convolve(padded[:,j],kx,mode="valid")
    padded=np.pad(smooth_x,((0,0),(py,py)),mode="constant")
    smooth_y=np.empty_like(mass)
    for i in range(mass.shape[0]):smooth_y[i,:]=np.convolve(padded[i,:],ky,mode="valid")
    clipped=np.clip(smooth_y,0.,None)
    original=float(mass.sum());after=float(clipped.sum())
    if original>0 and after>0:clipped*=original/after
    stages={"histogram":_digest(mass.tolist()),"sample_std":_digest([stdx,stdy]),
            "bandwidth":_digest([sx,sy]),"gaussian_kernel":_digest([kx.tolist(),ky.tolist()]),
            "convolution_x":_digest(smooth_x.tolist()),"convolution_y":_digest(smooth_y.tolist()),
            "mass_normalization":_digest(clipped.tolist())}
    state[PSYCH_SOURCE_KEY]={"source_fields":fields,"source_index":_digest(df.index.astype(str).tolist()),
                             "source_pressure":float(pressure),"legacy_stages":stages,
                             "source_values":source_values,"upstream_legacy":upstream_legacy}


def _property_fingerprints(value, path="", out=None):
    """Test-only structural receipts: retain field hashes, not weather arrays."""
    if out is None:out={}
    if isinstance(value,dict):
        for key,item in sorted(value.items()):
            # JSON pointer escaping keeps property paths unambiguous.
            part=str(key).replace("~","~0").replace("/","~1")
            _property_fingerprints(item,path+"/"+part,out)
    elif isinstance(value,list) and value and all(isinstance(item,dict) for item in value):
        for index,item in enumerate(value):
            _property_fingerprints(item,path+"/"+str(index),out)
    else:
        out[path or "/"]=_digest(value)
    return out


def _figure_property_receipt(figure):
    graph=json.loads(figure)
    return _property_fingerprints(graph)


def evidence(state):
    from plotly.io import to_json
    from .chart_lifecycle import DISPLAYED
    from .p6_report import REPORT_KEY
    result={"capture":state.get(CAPTURE_KEY), "displayed":[dict(_row(to_json(fig,validate=True,remove_uids=True),context,interpretation),key=key)
                         for fig,context,interpretation,key in state.get(DISPLAYED,[])],
            "saved":[_row(item["figure"],item["context"],item["interpretation"])
                     for item in state.get(REPORT_KEY,[])]}


    # Explicit, test-only trace evidence. Do not retain diagnostic arrays in
    # session state or add data to production figures/captured snapshots.
    import os
    if os.environ.get("IGE_R143_PROPERTY_EVIDENCE")=="1":
        result["property_evidence"]={
            "displayed":[{"key":key,"fields":_figure_property_receipt(to_json(fig,validate=True,remove_uids=True))}
                         for fig,context,interpretation,key in state.get(DISPLAYED,[])],
            "saved":[_figure_property_receipt(item["figure"]) for item in state.get(REPORT_KEY,[])]}
    if os.environ.get("IGE_E2_PSYCH_TRACE_EVIDENCE")=="1":
        rows=[]
        for fig,context,interpretation,key in state.get(DISPLAYED,[]):
            if context.get("page")!="Natural Ventilation":continue
            graph=json.loads(to_json(fig,validate=True,remove_uids=True))
            if not any(str(t.get("legendgroup","")).startswith("psych-zone-") for t in graph.get("data",[])):continue
            fields=("x","y","z","customdata","r","theta","values","lat","lon")
            rows.append({"key":key,"pressure":context.get("guide pressure Pa"),
                         "traces":[{"index":i,"type":t.get("type"),"name":t.get("name"),
                                    "arrays":{k:t[k] for k in fields if k in t},
                                    "properties_hash":_digest({k:v for k,v in t.items() if k not in fields})}
                                   for i,t in enumerate(graph.get("data",[]))]})
        if rows:
            inputs=state.get(PSYCH_SOURCE_KEY)
            if not inputs or not inputs.get("source_fields"):
                raise AssertionError("Psychrometric input evidence missing at chart boundary")
            rows[0].update(inputs)
            result["psych_trace_evidence"]=rows
    if os.environ.get("IGE_FQ3_UTCI_TRACE")=="1":
        from .i18n.chart_identity import identity_metadata
        rows=[]
        for fig,context,interpretation,key in state.get(DISPLAYED,[]):
            if identity_metadata(fig).get("title")!="Controlled UTCI sensitivity":continue
            graph=json.loads(to_json(fig,validate=True,remove_uids=True))
            rows.append({"key":key,"figure":graph,"context":context,"interpretation":interpretation})
        if rows:result["utci_sensitivity_trace"]=rows
    if os.environ.get("IGE_FQ5_SKY_TRACE")=="1":
        rows=[]
        for fig,context,interpretation,key in state.get(DISPLAYED,[]):
            if context.get("page")!="Sky and Daylight" or key!="p6_capture_Sky and Daylight_1":continue
            graph=json.loads(to_json(fig,validate=True,remove_uids=True))
            rows.append({"key":key,"figure":graph,"context":context,"interpretation":interpretation})
        if rows:result["sky_trace_evidence"]=rows
    if os.environ.get("IGE_E7_ADAPTIVE_TRACE_EVIDENCE")=="1":
        from .adaptive_trace_evidence import evidence as adaptive_evidence
        rows=[]
        for fig,context,interpretation,key in state.get(DISPLAYED,[]):
            if not isinstance(fig.layout.meta,dict) or not fig.layout.meta.get("adaptive_model"):continue
            rows.append({"key":key,"figure":json.loads(to_json(fig,validate=True,remove_uids=True)),
                         "interpretation":interpretation,"source":adaptive_evidence(state)})
        if rows:result["adaptive_trace_evidence"]=rows
    return result
