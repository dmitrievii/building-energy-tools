"""One canonical explorer control contract for EPW and measured data.

Option admission is a scientific policy, not a provider-specific UI.
Streamlit has no per-option disabled state; exclude forbidden choices and
disable a control with a single legal value. Preserve stable internal IDs.
"""
import os

def choice(area,state,label,options,*,key,index=0,format_func=str,**kwargs):
    from .i18n.widgets import localized_selectbox
    options=tuple(options)
    if not options:raise ValueError("No admitted explorer options")
    if len(set(options))!=len(options):raise ValueError("Duplicate explorer options")
    return localized_selectbox(area,state,label,options,key=key,index=index,
        format_func=format_func,disabled=len(options)==1,**kwargs)

def heatmap_options(policy=None):
    if policy is None:return ("Day","Week","Month"),("Hour of day","Year")
    dimensions=tuple(policy.heatmap_dimensions())
    periods=tuple(p for p in ("Day","Week","Month") if any(p in policy.heatmap_periods(d) for d in dimensions))
    return periods,dimensions

def heatmap_dimensions_for(period,policy=None):
    _,dimensions=heatmap_options(policy)
    return tuple(d for d in dimensions if policy is None or period in policy.heatmap_periods(d))

def native_period_label(value,policy):
    if value!="Native" or policy is None:return value
    return {"daily":"Daily","monthly":"Monthly","annual":"Annual"}.get(policy.resolution,value)

def qualification_receipts():
    # Test instrumentation must never be shown in the production interface.
    return any(os.environ.get(k) for k in (
        "IGE_R235HF1_BROWSER","IGE_R235_BROWSER_COUNTRY","IGE_R235A_BROWSER",
        "IGE_R235C_BROWSER","IGE_R233C3_BROWSER","IGE_R235Q_CLOUD_BROWSER",
        "IGE_R239_BROWSER","IGE_R237_FINAL_BROWSER","IGE_R243C_BROWSER"))
