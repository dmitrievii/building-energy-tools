"""R2.44A: measured-operation admission, using one live container budget.

This is an emergency safety boundary, not a memory allocator or an OOM guarantee.
Private data remain owned by their sessions. No automatic truncation, resampling,
source replacement, or deletion of saved user work is permitted.
"""
from contextlib import contextmanager
from datetime import date
from math import ceil
from threading import RLock, local
import gc
import logging
from . import p66_memory as memory

MIB=1024**2
FALLBACK_WORKING_BYTES=384*MIB
_LOCK=RLock()
_LOCAL=local()
LOG=logging.getLogger(__name__)

class AdmissionError(MemoryError):
    """The operation was refused before its next large allocation."""

def requested_rows(first,last,resolution):
    # Inclusive calendar dates, never expand calendar records to physical hours.
    days=(last-first).days+1
    if days<=0:raise ValueError("Reversed measured date interval")
    r=getattr(resolution,"value",resolution)
    if r in ("10min","t"):return days*144
    if r in ("hourly","h"):return days*24
    if r in ("daily","d"):return days
    if r in ("monthly","m"):return (last.year-first.year)*12+last.month-first.month+1
    if r in ("annual","y"):return last.year-first.year+1
    raise ValueError("Unsupported measured resolution: "+str(r))

def request_bytes(rows,fields,*,provider="geosphere",flags=0):
    # Conservative transient allowance: decoding, provider-frame merge,
    # normalization, index/metadata and coexistence with the active source.
    # Swiss archives are parsed with all columns; DWD may retain QC internally.
    width=max(1,int(fields)+int(flags))
    if provider=="meteoswiss":width=max(width,24)
    if provider=="dwd":width=max(width+4,8)
    return 32*MIB+int(rows)*(256+80*width)

def analysis_bytes(rows,fields):
    # Calendar helpers, per-field normalization, filtering, scientific
    # intermediates and one chart. Later stages check their own peaks.
    return 32*MIB+int(rows)*(200+48*max(1,int(fields)))

def overlay_bytes(points):
    # Tidy table, metadata, gap sentinels, figure and serialization temporaries.
    return 24*MIB+int(points)*640

def _reserve(cap):
    return min(192*MIB,max(64*MIB,int(cap*.15)))

def _fits(extra,reading):
    if reading is None:return extra<=FALLBACK_WORKING_BYTES
    used,cap=reading
    return used+extra+_reserve(cap)<cap

def require(extra,stage,*,state=None,recover=False):
    extra=max(0,int(extra))
    reading=memory.container_memory()
    if not _fits(extra,reading) and recover:
        # Only the current session's recomputable caches. Never release its
        # active data, comparison records, reports or prepared downloads.
        if state is not None:
            from .byte_cache import clear_session_caches
            clear_session_caches(state)
        gc.collect()
        memory._trim_allocator()
        reading=memory.container_memory()
        if not _fits(extra,reading):
            # Server-owned recomputable caches may retain catalogue and map
            # objects after selection. Evict only these registered caches;
            # session-owned active datasets and saved work remain untouched.
            from .byte_cache import clear_recomputable_caches
            clear_recomputable_caches()
            gc.collect()
            memory._trim_allocator()
            reading=memory.container_memory()
    if not _fits(extra,reading):
        budget=FALLBACK_WORKING_BYTES if reading is None else max(0,reading[1]-reading[0]-_reserve(reading[1]))
        LOG.warning("R244A admission refused stage=%s estimated=%s available=%s reading=%s",stage,extra,budget,reading)
        raise AdmissionError(f"{stage}: insufficient memory headroom "
            f"(estimated additional {ceil(extra/MIB)} MiB, available {budget//MIB} MiB). "
            "Reduce the number of variables or the requested period, or release unused resources in Service & Diagnostics. "
            "Previously loaded data are retained.")
    return {"stage":stage,"estimated_extra_bytes":extra,"container":reading}

@contextmanager
def operation(stage,extra,*,state=None):
    """Serialize measured heavy work across sessions in this process.

    Never wait on a competing long request in the Streamlit script thread.
    Nested operations use the same lease and check actual current headroom,
    not a second independent budget. Release on error and Streamlit rerun.
    """
    outer=not getattr(_LOCAL,"depth",0)
    if not _LOCK.acquire(blocking=False):
        raise AdmissionError("Another measured-climate operation is using the shared memory budget. Retry after it completes.")
    previous_state=getattr(_LOCAL,"state",None)
    if state is not None:_LOCAL.state=state
    _LOCAL.depth=getattr(_LOCAL,"depth",0)+1
    try:
        receipt=require(extra,stage,state=state,recover=outer)
        if state is not None:state["_r244a_last_admission"]=receipt
        yield receipt
    finally:
        _LOCAL.depth-=1
        _LOCAL.state=previous_state
        _LOCK.release()

def checkpoint(stage,extra=16*MIB):
    # Standalone providers and pre-existing unit tests keep their original
    # behavior. Production measured requests own a lease.
    if getattr(_LOCAL,"depth",0):
        return require(extra,stage)
    return None

def load(st,label,provider,resolution,first,last,selected,flags,fetch,activate):
    from .measured_progress import display,emit
    with display(st,label,provider):
        rows=requested_rows(first,last,resolution)
        from .source_acquisition import source_scope,request_plan
        plan=request_plan(rows,len(selected),provider=provider,flags=len(flags))
        with operation("Measured download",plan["conservative_admission_bytes"],state=st.session_state):
            with source_scope() as source:
                dataset=fetch()
                if source is not None:
                    dataset.data.attrs["r247b_source_transport"]={**source["receipt"],"admission":plan}
                emit("validate")
                frame=dataset.data
                checkpoint("Measured dataset activation",analysis_bytes(len(frame),len(frame.columns)))
                emit("activate")
                activate(dataset)
                from .measured_progress import qualification
                if qualification():
                    # Only a provider-bound dataset can attest request provenance.
                    # Progress-only fixtures may legitimately have no receipt.
                    binding=frame.attrs.get("r235_provider_binding")
                    provenance=getattr(dataset,"provenance",None)
                    if binding and provenance is not None and getattr(dataset,"climate_id",None):
                        st.session_state["_r248_activation_receipt"]={"binding":binding,
                            "source_reference":provenance.source_reference,"rows":len(frame),"climate_id":dataset.climate_id}
    return dataset

def analysis(dataset,state):
    frame=dataset.data
    return operation("Measured analysis",analysis_bytes(len(frame),len(frame.columns)),state=state)

def bound_analysis(dataset,state,*,kind,rows,fields=1):
    """Lease for an operation on already materialized, validated fields.

    Full-source normalization/preparation still uses analysis(). Here the
    source and bound fields are already included in live cgroup usage.
    Single-field projections/filters/chart work retain a substantial per-row
    allowance; progressive routes retain one active series' work plus fixed
    overhead. Their actual figure/ZIP allocations have further checkpoints.
    Never use this for unbound inputs or unrestricted physical aggregation.
    """
    rows=int(rows);fields=int(fields)
    if rows<0 or fields<1:raise ValueError("Invalid bound operation dimensions")
    if kind in ("histogram","box","heatmap-year","native-export"):
        if fields!=1:raise ValueError("Single-field operation requires one bound field")
        extra=32*MIB+rows*384
    elif kind in ("progressive-native-overlay","virtual-native-meteogram"):
        # Full-view scans and one series' LOD allocation, plus bounded
        # retained panel traces. ZIP materialization has its own live guard.
        extra=64*MIB+rows*128+fields*2*MIB
    else:
        raise ValueError("Unqualified bound operation "+str(kind))
    # Do not impose a new larger outer estimate on formerly qualified
    # narrow workloads. The existing per-stage guards remain authoritative.
    extra=min(extra,analysis_bytes(len(dataset.data),len(dataset.data.columns)))
    return operation("Bound measured "+kind,extra,state=state)

def chart_checkpoint(fig):
    if not getattr(_LOCAL,"depth",0):return
    points=0
    for trace in fig.data:
        for axis in ("x","y","z"):
            value=getattr(trace,axis,None)
            if value is not None:
                shape=getattr(value,"shape",None)
                if shape is not None:
                    from math import prod
                    points+=prod(shape)
                else:
                    try:points+=len(value)
                    except TypeError:pass
    checkpoint("Chart serialization",16*MIB+points*96)


def cache_allowed(extra):
    """Do not add discretionary cache allocations under shared pressure."""
    if not getattr(_LOCAL,"depth",0):return True
    return _fits(max(0,int(extra)),memory.container_memory())

def native_download(st,frame,label,filename,key,serialize):
    """Keep normal small downloads immediate; prepare large CSV on request."""
    estimated=len(frame)*(48+32*len(frame.columns))
    if estimated>8*MIB:
        from .i18n.settings import setting_text
        if not st.button(setting_text(st.session_state,"Prepare download"),key=key+"_prepare"):
            return
    checkpoint("Native CSV preparation",16*MIB+estimated)
    payload=serialize()
    checkpoint("Native CSV download buffer",len(payload)*2+8*MIB)
    st.download_button(label,payload,file_name=filename,mime="text/csv",key=key,on_click="ignore")


def active_state(dataset):
    """Only an activated, session-owned measured source admits persistent science."""
    state=getattr(_LOCAL,"state",None)
    return state if state is not None and state.get("active_canonical_climate") is dataset else None


def active_dataset():
    """Private active scientific-cache owner, only within a measured lease."""
    state=getattr(_LOCAL,"state",None)
    return state.get("active_canonical_climate") if state is not None else None
