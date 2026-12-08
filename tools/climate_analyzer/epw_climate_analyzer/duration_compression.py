"""Lossless horizontal-run reduction of ranked empirical duration polylines.

Only interior ranks of strictly equal consecutive ordinates are removed. A run
of length L contributes min(L,2) vertices. The geometry on linear axes is
identical; every original rank can be reconstructed without the source frame.
No quantization, tolerance-based simplification or WebGL float conversion.
"""
import numpy as np
import pandas as pd
from .measured_memory import checkpoint
from .byte_cache import MIB

MIN_ROWS=20_000
# Account for the extra rank coordinate in the compact payload. Retain the
# original path if the reduction is not substantial.
MAX_VERTEX_FRACTION=.5

def vertices(values,column,axis):
    n=len(values)
    if n<MIN_ROWS or axis not in ("duration_hours","probability"):
        return values,None
    if not pd.api.types.is_numeric_dtype(values[column].dtype):
        return values,None
    y=values[column].to_numpy(dtype=float,na_value=np.nan)
    if not np.isfinite(y).all():return values,None
    # Compare values exactly, preserving the distinction between signed zero.
    changed=(y[1:]!=y[:-1])|((y[1:]==0)&(np.signbit(y[1:])!=np.signbit(y[:-1])))
    keep=np.zeros(n,dtype=bool);keep[0]=keep[-1]=True
    keep[:-1]|=changed;keep[1:]|=changed
    if np.count_nonzero(keep)>n*MAX_VERTEX_FRACTION:return values,None
    # Native duration_curve always emits a regular rank grid; do not silently
    # accept any unrelated irregular coordinates passed to this helper.
    ranks=np.arange(1,n+1,dtype=np.int64)
    if not np.array_equal(values["rank_hour"].to_numpy(),ranks):return values,None
    interval=None
    if axis=="duration_hours":
        interval=float(values["duration_hours"].iloc[0])
        if not np.isfinite(interval) or interval<=0:return values,None
        if not np.array_equal(values["duration_hours"].to_numpy(),ranks.astype(float)*interval):return values,None
    elif not np.array_equal(values["exceedance_fraction"].to_numpy(),ranks/n):
        return values,None
    contract={"version":1,"count":n,"axis":axis,"interval_hours":interval}
    return values.iloc[np.flatnonzero(keep)],contract

def mark_trace(trace,drawn,contract):
    meta=dict(trace.meta or {})
    meta["r245b_duration"]=contract
    trace.update(meta=meta,customdata=drawn["rank_hour"].to_numpy(dtype=np.int64))
    # Preserve the actual original endpoint ranks, and let SVG simplify
    # presentation only as it already does for the unreduced polyline.
    return trace

def expand_trace(trace):
    """Recover the original chart CSV rank grid exactly, even after cloning."""
    contract=trace.meta["r245b_duration"]
    n=int(contract["count"])
    ranks=np.asarray(trace.customdata,dtype=np.int64)
    y=np.asarray(trace.y,dtype=float)
    if (contract.get("version")!=1 or len(ranks)!=len(y) or len(ranks)<2 or
            ranks[0]!=1 or ranks[-1]!=n or np.any(np.diff(ranks)<=0) or not np.isfinite(y).all()):
        raise ValueError("Invalid compressed duration rank contract")
    lengths=np.diff(ranks)
    same=(y[:-1]==y[1:])&((y[:-1]!=0)|(np.signbit(y[:-1])==np.signbit(y[1:])))
    if np.any((lengths>1)&~same):raise ValueError("Non-horizontal duration span")
    checkpoint("Exact duration CSV expansion",16*MIB+n*72)
    full=np.r_[np.repeat(y[:-1],lengths),y[-1]]
    rank=np.arange(1,n+1,dtype=np.int64)
    axis=contract["axis"]
    if axis=="duration_hours":
        interval=float(contract["interval_hours"])
        if not np.isfinite(interval) or interval<=0:raise ValueError("Invalid duration interval")
        x=rank.astype(float)*interval
    elif axis=="probability":x=(rank/n)*100
    else:raise ValueError("Unknown duration axis")
    if not np.array_equal(x[ranks-1],np.asarray(trace.x,dtype=float)):
        raise ValueError("Compressed duration coordinate mismatch")
    return pd.DataFrame(dict(point=rank-1,x=x,y=full))
