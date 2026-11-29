"""E7-Q2 opt-in diagnostics only; exact values from the actual calculation."""
from __future__ import annotations
import numpy as np
import pandas as pd
import streamlit as st

CALC_KEY="_ige_e7_adaptive_calc_trace"
SELECT_KEY="_ige_e7_adaptive_select_trace"

def vector(values):
    a=np.asarray(values,dtype=float)
    return {"shape":list(a.shape),"values":[float(v).hex() for v in a.ravel(order="C")]}

def table(frame):
    return {"index":frame.index.astype(str).tolist(),"columns":[str(c) for c in frame.columns],"data":vector(frame.to_numpy(dtype=float))}

def record_calculation(df,daily,weights,previous,products,rm,result):
    st.session_state[CALC_KEY]={
        "source_index":df.index.astype(str).tolist(),
        "source_temperature":vector(pd.to_numeric(df["dry_bulb_temperature_c"],errors="coerce")),
        "daily":table(daily.to_frame("daily")),
        "weights":vector(weights),
        "previous":table(previous),
        "products":table(products),
        "running_mean":table(rm.to_frame("running_mean")),
        "bands":table(result),
        "native_interval":str(df.attrs.get("canonical_native_interval_minutes")),
    }

def record_selection(source,unfiltered,selected):
    keys=[c for c in source if str(c).startswith("p3_adaptive_")]
    st.session_state[SELECT_KEY]={
        "source_index":source.index.astype(str).tolist(),
        "source_temperature":vector(pd.to_numeric(source["dry_bulb_temperature_c"],errors="coerce")),
        "attached_fields":table(source[keys]) if keys else None,
        "daily_authority":table(unfiltered),
        "selected_bands":table(selected),
    }

def evidence(state):
    selected=state.get(SELECT_KEY)
    if not selected:raise AssertionError("Missing selected adaptive scientific evidence")
    return {"calculation":state.get(CALC_KEY),"selection":selected}
