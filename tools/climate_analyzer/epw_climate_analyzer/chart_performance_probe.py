"""Opt-in, server-controlled R2.45B synthetic application qualification.

Only CI sets IGE_R245B_BROWSER_YEARS. No production profiling receipt or data
injection otherwise. Session-local counters correlate each completed script
with its actual plotted figure in the browser; no global user payloads.
"""
import os
from contextvars import ContextVar
from time import perf_counter
_ACTIVE=ContextVar("r245b_probe",default=None)
Q="dry_bulb_temperature_c"

def enabled():
    return os.environ.get("IGE_R245B_BROWSER_YEARS") in ("1","10","47","100")

def fixture(years):
    import pandas as pd
    import numpy as np
    from .climate_model import CanonicalClimateDataset,ClimateLocation,ClimateTemporalMetadata,ClimateProvenance
    if years not in (1,10,47,100):raise ValueError("Unqualified benchmark length")
    end="2026-12-09" if years==47 else f"{1980+years}-01-01"
    idx=pd.date_range("1980-01-01",end,freq="h",inclusive="left",tz="UTC")
    x=np.arange(len(idx),dtype=float)
    values=np.round(11+11*np.sin(x/(365.2425*24)*2*np.pi)+3*np.sin(x/24*2*np.pi),1)
    values[::157]=np.nan
    frame=pd.DataFrame({Q:values},index=idx)
    return CanonicalClimateDataset("synthetic:r245b","Synthetic hourly air temperature — performance qualification",frame,
        ClimateLocation(48.,16.,200.,"Fixture","AT","AUT","fixture"),
        ClimateTemporalMetadata(60,"historical","UTC","unknown"),
        ClimateProvenance("Synthetic","Chart workload","fixture","Synthetic"))

def seed_fixture(state,activate,navigation_key):
    if not enabled() or state.get("_r245b_fixture_seeded"):return
    from .measured_memory import operation,request_bytes
    years=int(os.environ["IGE_R245B_BROWSER_YEARS"])
    with operation("Synthetic chart benchmark",request_bytes(years*8784,1),state=state):
        ds=fixture(years)
        activate(ds)
        state[navigation_key]="Temperature"
        state["_r245b_fixture_seeded"]=True

def begin():
    if not enabled():return None
    import uuid
    return _ACTIVE.set({"run":uuid.uuid4().hex,"start":perf_counter(),"stages":{},"chart":None})

def clock():
    if _ACTIVE.get() is not None:return perf_counter()
    from .website_performance_probe import clock as website_clock
    return website_clock()

def record(name,started):
    from .website_performance_probe import record as website_record
    website_record(name,started)
    p=_ACTIVE.get()
    if p is not None and started is not None:
        p["stages"][name]=p["stages"].get(name,0.)+perf_counter()-started

def mark_chart(fig):
    p=_ACTIVE.get()
    if p is None:return
    meta=dict(fig.layout.meta or {})
    meta["r245b_benchmark_run"]=p["run"]
    fig.update_layout(meta=meta)
    traces=[]
    for trace in fig.data:
        m=trace.meta if isinstance(trace.meta,dict) else {}
        traces.append({"type":trace.type,"vertices":len(trace.y) if trace.y is not None else 0,
            "duration":m.get("r245b_duration"),"reduction":m.get("r245a_reduction")})
    p["chart"]={"title":str(fig.layout.title.text or ""),"traces":traces}

def finish(token,st,completed):
    if token is None:return
    p=_ACTIVE.get()
    try:
        if not completed or p["chart"] is None:return
        import json
        from .scientific_cache import inventory
        ds=st.session_state.get("active_canonical_climate")
        payload=dict(run=p["run"],server_seconds=perf_counter()-p["start"],
                     rows=len(ds.data),stages=p["stages"],chart=p["chart"],
                     cache=inventory(st.session_state))
        with st.container(key="_r245b_interaction_receipt"):
            st.text(json.dumps(payload,sort_keys=True,default=str))
    finally:_ACTIVE.reset(token)


def record_presentation(fig,transport,local,*,source=None):
    p=_ACTIVE.get()
    if p is None or p["chart"] is None:return
    import numpy as np
    from hashlib import sha256
    # Record actual published traces, not just the pre-presentation figure.
    traces=[]
    for t in fig.data:
        shape=np.shape(t.z) if t.type in ("heatmap","contour") else ()
        row={"type":t.type,"shape":list(shape),"cells":int(np.prod(shape)) if shape else 0,
            "opacity":getattr(t,"opacity",None)}
        if t.type=="heatmap":
            z=np.array(t.z,dtype="<f8",order="C",copy=True)
            z.view("<u8")[np.isnan(z)]=0x7ff8000000000000
            row["matrix_sha256"]=sha256(z.tobytes(order="C")).hexdigest()
        traces.append(row)
    p["chart"]["presentation"]={"mode":local.get("mode"),"geometry":local.get("geometry"),
                                  "traces":traces,"transport":transport}

    if source is not None:
        from .progressive_heatmap import matrix_digest
        t=next(t for t in source.data if t.type=="heatmap")
        p["chart"]["presentation"]["r247e_source"]={"shape":list(np.shape(t.z)),"sha256":matrix_digest(t.z),
            "first":str(t.x[0]) if len(t.x) else transport["first"],"last":str(t.x[-1]) if len(t.x) else transport["last"]}
        p["chart"]["presentation"]["r247e_view"]=(fig.layout.meta or {}).get("r247e_progressive")
