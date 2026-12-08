"""R2.46A qualification-only, session-correlated critical-path census."""
from contextvars import ContextVar
from contextlib import contextmanager
from time import perf_counter
from threading import RLock
import os,math
from collections import Counter
_RUN=ContextVar("r246a_website_run",default=None)
_HTTP_DEPTH=ContextVar("r246a_http_depth",default=0)
_LOCK=RLock()
MAX_SPANS=512
MAX_COUNTERS=256
MAX_OPERATIONS=512
RECEIPT="_r246a_pipeline_receipt"

def enabled():return os.environ.get("IGE_R246A_CENSUS")=="1"

def _sample():
    from .memory_lifecycle import memory_snapshot
    m=memory_snapshot()
    return {k:int(m[k]) for k in ("used","limit","process_rss") if isinstance(m.get(k),(int,float))}

def begin():
    if not enabled():return None
    import uuid
    install_transport_probe()
    return _RUN.set({"id":uuid.uuid4().hex,"start":perf_counter(),"before":_sample(),
        "spans":[],"counters":Counter(),"operations":{},"charts":0,
        "dropped_spans":0,"dropped_counters":0,"dropped_operations":0})

def clock():return perf_counter() if _RUN.get() is not None else None

def record(name,started,*,end=None,category="application"):
    p=_RUN.get()
    if p is None or started is None:return
    end=perf_counter() if end is None else end
    if not (math.isfinite(started) and math.isfinite(end) and end>=started):return
    if len(p["spans"])>=MAX_SPANS:
        p["dropped_spans"]+=1;return
    p["spans"].append({"name":str(name)[:120],"category":category,
        "start_s":max(0.,started-p["start"]),"end_s":max(0.,end-p["start"])})

def record_elapsed(name,seconds,category="application"):
    if _RUN.get() is None:return
    end=perf_counter()
    record(name,end-float(seconds),end=end,category=category)

def count(name,n=1):
    p=_RUN.get()
    if p is None:return
    name=str(name)[:120]
    if name not in p["counters"] and len(p["counters"])>=MAX_COUNTERS:
        p["dropped_counters"]+=1;return
    p["counters"][name]+=n

def operation(namespace,key,outcome):
    p=_RUN.get()
    if p is None:return
    # Compare keys only in this run. Never emit their values or hashes.
    identity=(namespace,key)
    if identity not in p["operations"] and len(p["operations"])>=MAX_OPERATIONS:
        p["dropped_operations"]+=1;return
    p["operations"].setdefault(identity,Counter())[outcome]+=1
    count("scientific."+str(namespace)+"."+outcome)

def interval_union(spans):
    total=0.;last=None
    for a,b in sorted((float(r["start_s"]),float(r["end_s"])) for r in spans):
        if b<=a:continue
        if last is None or a>last:total+=b-a;last=b
        elif b>last:total+=b-last;last=b
    return total

def install_transport_probe():
    # Context-local timing only. Streamed body consumption after send and
    # background worker transport are not measured by this wrapper.
    import requests
    from functools import wraps
    with _LOCK:
        original=requests.sessions.Session.send
        if getattr(original,"_r246a_probe",False):return
        @wraps(original)
        def timed(self,*args,**kwargs):
            if _RUN.get() is None or _HTTP_DEPTH.get():return original(self,*args,**kwargs)
            started=clock();token=_HTTP_DEPTH.set(1)
            count("http.requests")
            try:
                response=original(self,*args,**kwargs)
                count("http.status."+str(response.status_code//100)+"xx")
                return response
            except Exception:
                count("http.errors");raise
            finally:
                _HTTP_DEPTH.reset(token)
                record("requests.Session.send",started,category="external_http")
        timed._r246a_probe=True
        requests.sessions.Session.send=timed

@contextmanager
def publication(fig):
    p=_RUN.get()
    if p is None:yield;return
    p["charts"]+=1
    old=fig.layout.meta
    if old is not None and not isinstance(old,dict):yield;return
    fig.layout.meta={**(old or {}),"r246a_run_id":p["id"]}
    try:yield
    finally:fig.layout.meta=old

def finish(token,st,completed,page):
    if token is None:return
    p=_RUN.get()
    try:
        if not completed:return
        import json
        state=st.session_state
        seq=int(state.get("_r246a_sequence",0))+1
        state["_r246a_sequence"]=seq
        elapsed=perf_counter()-p["start"]
        spans=p["spans"]
        covered=min(elapsed,interval_union([r for r in spans if r["name"]!="script rerun"]))
        repeat={}
        for (namespace,_),counts in p["operations"].items():
            if counts.get("build",0)>1:repeat[namespace]=repeat.get(namespace,0)+counts["build"]-1
        ds=state.get("active_canonical_climate")
        payload={"schema":1,"run":p["id"],"sequence":seq,"page":str(page),
            "source_kind":"measured" if ds is not None else "epw" if state.get("active_climate_file") is not None else "none",
            "source_rows":len(ds.data) if ds is not None else None,
            "server_seconds":elapsed,"attributed_union_seconds":covered,
            "unattributed_server_seconds":max(0.,elapsed-covered),
            "spans":spans,"counters":dict(p["counters"]),"same_key_repeat_builds":repeat,
            "charts":p["charts"],"memory_before":p["before"],"memory_after":_sample(),
            "dropped":{"spans":p["dropped_spans"],"counters":p["dropped_counters"],"operations":p["dropped_operations"]}}
        with st.container(key=RECEIPT):st.text(json.dumps(payload,sort_keys=True))
    finally:_RUN.reset(token)
