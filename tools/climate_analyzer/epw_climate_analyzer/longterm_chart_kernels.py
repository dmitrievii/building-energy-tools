"""Exact long-record statistical payloads. Private session cache, no disk persistence.

A content digest includes every selected index/value, not just row count and
endpoints. Existing session source ownership and bounded eviction are reused.
Raw observations remain authoritative; reductions are chart-only.
"""
import hashlib
import numpy as np
import pandas as pd
from .temporal_filtering import time_basis
from .measured_memory import active_dataset,checkpoint
from .scientific_cache import cached
from .byte_cache import MIB

MIN_ROWS=100_000
# Limit first production compact distribution route to canonical air/dew/ground
# temperature quantities. Other domains' chart contracts remain untouched.
TEMPERATURES=frozenset(("dry_bulb_temperature_c","dew_point_temperature_c","wet_bulb_temperature_c",
    "ground_temperature_0_10m_c","ground_temperature_0_20m_c","ground_temperature_0_50m_c",
    "ground_temperature_1_00m_c","ground_temperature_2_00m_c"))

def compact_admitted(df,column):
    return (len(df)>=MIN_ROWS and column in TEMPERATURES and
            pd.api.types.is_float_dtype(df[column].dtype) and
            not np.isinf(df[column].to_numpy(dtype=float,na_value=np.nan)).any() and
            df[column].notna().any())

def _key(df,column,options,hours):
    idx=pd.DatetimeIndex(df.index)
    digest=hashlib.blake2b(digest_size=32)
    def add(values):
        array=np.ascontiguousarray(values)
        digest.update(str(array.dtype).encode()+b"\x00")
        digest.update(memoryview(array).cast("B"))
    add(idx.asi8)
    add(df[column].to_numpy(dtype=np.float64,na_value=np.nan))
    if hours and "hour_of_day" in df:
        add(pd.to_numeric(df["hour_of_day"],errors="coerce").to_numpy(dtype=np.float64,na_value=np.nan))
    return (column,str(idx.tz),str(idx.dtype),str(df[column].dtype),time_basis(df),len(df),
            hours and "hour_of_day" in df,digest.hexdigest(),options)

def _admitted_cache(df,column):
    return (len(df)>=MIN_ROWS and isinstance(df.index,pd.DatetimeIndex)
            and column in df and pd.api.types.is_float_dtype(df[column].dtype))

def cached_frame(df,column,namespace,options,build,*,hours=False):
    dataset=active_dataset()
    if dataset is None or not _admitted_cache(df,column):return build()
    checkpoint("Chart cache fingerprint",8*MIB+len(df)*24)
    return cached(dataset,"r245a-"+namespace,_key(df,column,options,hours),build,lambda v:v.copy(deep=True))

def histogram(df,column,bins,weight):
    def build():
        checkpoint("Exact histogram reduction",8*MIB+len(df)*16)
        values=df[column].dropna().to_numpy(dtype=float)
        # Exact count in explicit equally spaced bins covering all observations.
        # Left-closed/right-open, except the last bin includes its upper edge.
        counts,edges=np.histogram(values,bins=int(bins))
        return pd.DataFrame(dict(left=edges[:-1],right=edges[1:],
            center=edges[:-1]+np.diff(edges)/2,count=counts,weight=counts*weight))
    return cached_frame(df,column,"histogram",(int(bins),float(weight)),build)

def plotly_quantile(sorted_values,p):
    # Plotly.js stats.interp, Langford method 10 (Hazen): n*p - 0.5.
    rank=float(np.clip(len(sorted_values)*p-.5,0,len(sorted_values)-1))
    fraction=rank-np.floor(rank)
    return float(fraction*sorted_values[int(np.ceil(rank))]+(1-fraction)*sorted_values[int(np.floor(rank))])

def _box_group(values):
    values=np.sort(np.asarray(values,dtype=float))
    q1,med,q3=(plotly_quantile(values,p) for p in (.25,.5,.75))
    # Match Plotly.js findBin tolerance and its fence clamps to Q1/Q3.
    tol=(values[-1]-values[0])/max(len(values)-1,1)*1e-9
    i=min(np.searchsorted(values,2.5*q1-1.5*q3-tol,side="left"),len(values)-1)
    j=max(np.searchsorted(values,2.5*q3-1.5*q1+tol,side="right")-1,0)
    lower=min(q1,values[i]);upper=max(q3,values[j])
    out=values[(values<lower)|(values>upper)]
    return dict(q1=q1,median=med,q3=q3,lower=lower,upper=upper,count=len(values),
                minimum=values[0],maximum=values[-1]),out

def box_statistics(df,column,chronological):
    def build():
        checkpoint("Exact monthly box reduction",16*MIB+len(df)*40)
        values=df[column].dropna()
        idx=pd.DatetimeIndex(values.index)
        groups=idx.year*12+idx.month-1 if chronological else idx.month-1
        rows=[];outs=[]
        from calendar import month_abbr
        for key,group in values.groupby(groups,sort=True):
            year,month=divmod(int(key),12)
            period=f"{month_abbr[month+1]} {year:04d}" if chronological else month_abbr[month+1]
            row,out=_box_group(group.to_numpy())
            rows.append(dict(period=period,**row))
            if len(out):outs.append(pd.DataFrame(dict(period=period,value=out)))
        return pd.DataFrame(rows),pd.concat(outs,ignore_index=True) if outs else pd.DataFrame(columns=["period","value"])
    dataset=active_dataset()
    if dataset is None or not _admitted_cache(df,column):return build()
    return cached(dataset,"r245a-box",_key(df,column,(bool(chronological),),False),build,
                  lambda pair:tuple(v.copy(deep=True) for v in pair))
