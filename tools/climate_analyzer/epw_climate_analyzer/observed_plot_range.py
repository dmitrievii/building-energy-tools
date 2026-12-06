"""Presentation-only envelope of a selected measured field.

Never drop internal gaps, replace missing measurements, change source rows,
or derive coverage from the plotted frame. Zero and signed values are valid.
"""
import numpy as np
import pandas as pd

def observed_plot_frame(frame,column,*,categorical=False):
    if column not in frame.columns:
        raise KeyError(column)
    if not isinstance(frame.index,pd.DatetimeIndex):
        return frame
    if not frame.index.is_monotonic_increasing:
        raise ValueError("Measured reference labels must be ordered")
    v=frame[column]
    if categorical:
        valid=v.notna().to_numpy(dtype=bool)
    else:
        valid=np.isfinite(pd.to_numeric(v,errors="coerce").to_numpy(dtype=float,na_value=np.nan))
    pos=np.flatnonzero(valid)
    if not len(pos):return frame.iloc[:0].copy()
    if pos[0]==0 and pos[-1]==len(frame)-1:return frame
    return frame.iloc[pos[0]:pos[-1]+1].copy()

def measured_plot_frame(frame,column):
    """Apply only to historical/reference routes; never to EPW typical years."""
    if frame.attrs.get("canonical_calendar_mode")=="historical" or frame.attrs.get("r237_reference_resolution"):
        return observed_plot_frame(frame,column,
            categorical=frame.attrs.get("r237_reference_statistic")=="category")
    return frame
