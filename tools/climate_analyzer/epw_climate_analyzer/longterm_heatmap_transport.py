"""Exact regular-calendar transport for large, Cartesian tile heatmaps.

Use one authoritative matrix, never resample or quantize it. Plotly's native
scaled x coordinate represents contiguous local civil dates by start + step.
Temporary publication-only change; scientific/export/report figure remains
explicit, including all NaNs and exact original string coordinates.
"""
from contextlib import contextmanager
import re
import numpy as np
import pandas as pd

MIN_CELLS=100_000
DAY_MS=86_400_000
_DATE=re.compile(r"\d{4}-\d{2}-\d{2}\Z")

def _meta(trace):
    return trace.meta if isinstance(trace.meta,dict) else {}

def _candidate(fig):
    traces=[t for t in fig.data if not _meta(t).get("presentation_only_trace")]
    if len(traces)!=1 or traces[0].type!="heatmap":return None
    t=traces[0]
    if _meta(t).get("heatmap_semantics")!="continuous":return None
    if t.visible in (False,"legendonly") or t.opacity==0 or t.x is None or t.y is None:return None
    if getattr(fig,"frames",()) or t.transpose or t.xperiod or t.yperiod:return None
    if (t.xaxis or "x")!="x" or (t.yaxis or "y")!="y":return None
    if fig.layout.xaxis.type!="date" or fig.layout.xaxis.rangebreaks:return None
    if str(fig.layout.yaxis.title.text or "").lower() not in ("hour of day","hour","clock hour","analysis clock hour"):
        # Localized or overridden titles may still use the frozen canonical label.
        from .i18n.chart_identity import canonical_axis_title
        if canonical_axis_title(fig,"yaxis").lower() not in ("hour of day","hour","clock hour","analysis clock hour"):return None
    shape=np.shape(t.z)
    if len(shape)!=2 or shape!=(len(t.y),len(t.x)) or shape[0]>24 or shape[0]*shape[1]<MIN_CELLS:return None
    return t

def large_temporal_grid(fig):
    return _candidate(fig) is not None

def _regular_dates(t):
    x=t.x
    if len(x)<2 or not all(isinstance(v,str) and _DATE.fullmatch(v) for v in x):return None
    try:
        # NumPy day ordinals are independent of DST and preserve skipped
        # civil labels already present in the authoritative matrix.
        days=np.asarray(x,dtype="datetime64[D]").astype("int64")
    except (ValueError,TypeError,OverflowError):return None
    if not np.all(np.diff(days)==1):return None
    return str(x[0])

@contextmanager
def compact_transport(fig):
    t=_candidate(fig)
    # Explicit contour, circular and hybrid options retain their ordinary
    # path. Never remove a generated layer selected by the user.
    if t is None or any(v.type in ("contour","barpolar","scatterpolar") for v in fig.data):
        yield None;return
    first=_regular_dates(t)
    if first is None:
        yield None;return
    original={key:getattr(t,key) for key in ("x","x0","dx","xtype","meta")}
    cells=int(np.prod(np.shape(t.z)))
    contract={"version":1,"columns":len(t.x),"rows":len(t.y),"cells":cells,
              "first":first,"last":str(t.x[-1]),"step_ms":DAY_MS}
    try:
        # An empty coordinate array is ignored by Plotly's explicitly
        # scaled x-axis, just like an absent array. Unlike x=None, it keeps
        # the existing x property in its original insertion position.
        # This preserves byte-level JSON/report snapshot identity on restore
        # without touching the matrix or using private Plotly properties.
        t.update(x=[],x0=first,dx=DAY_MS,xtype="scaled",meta={**_meta(t),"r245c_regular_calendar":contract})
        yield contract
    finally:
        # Plotly.update recursively merges dictionary-valued meta. Assign
        # the previous metadata directly so no transport tag leaks to reports.
        t.update(**{key:value for key,value in original.items() if key!="meta"})
        t.meta=original["meta"]
