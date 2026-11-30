"""R2.11 source-bound, low-memory cross-chapter report synthesis.

Computed from the selected observations at capture time. Both HTML and PDF
consume this same small frozen evidence record, keeping saved-source scopes
distinct after the active climate changes.
"""
from __future__ import annotations

import math
import pandas as pd

from .aggregations import native_interval_hours

T="dry_bulb_temperature_c"
W="humidity_ratio_g_kg"
V="wind_speed_m_s"
G="global_horizontal_radiation_wh_m2"
P="liquid_precipitation_depth_mm"
H="moist_air_enthalpy_kj_kg"


def _numeric(df,column):
    if column not in df:
        return pd.Series(float("nan"),index=df.index)
    return pd.to_numeric(df[column],errors="coerce").replace(
        [float("inf"),-float("inf")],float("nan"),
    )


def cross_chapter_synthesis(df):
    """Return compact observed metrics and affirmative, quantified design findings.

    No model is inferred when required columns or native hourly resolution are
    absent. Every duration uses the declared source cadence.
    """
    if df is None or df.empty:
        return {"rows":[],"interpretation":""}
    dt=native_interval_hours(df)
    n=len(df)
    monthly=str(df.attrs.get("canonical_native_resolution","")).lower()=="monthly"
    from .i18n.report_statistics import record,display_records,finding,findings_text
    rows=[]
    findings=[]
    def add(label,key,valid,**fields):
        rows.append(record(label,key,fields,valid,n))
    t=_numeric(df,T)
    if t.notna().any():
        add("outdoor_t","outdoor_range",t.count(),mean=[float(t.mean()),1,False],low=[float(t.min()),1,False],high=[float(t.max()),1,False])
        if not monthly:
            cold=int(t.lt(18).sum())*dt
            warm=int(t.gt(26).sum())*dt
            add("temperature_screen","screen_hours",t.count(),cold=[cold,1],warm=[warm,1])
            findings.append(finding("cold_note" if cold>warm else "warm_note" if warm>cold else "equal_note",cold=[cold,0],warm=[warm,0]))
    w=_numeric(df,W)
    if w.ge(0).any():
        valid=w.where(w.ge(0))
        add("outdoor_w","moist_mean",valid.count(),value=[float(valid.mean()),1,False])
        if not monthly:
            damp=float(valid.gt(10).sum())*dt
            add("moisture_screen","damp",valid.count(),value=[damp,1])
            if damp:findings.append(finding("damp_note",value=[damp,0]))
    v=_numeric(df,V).where(lambda x:x.ge(0))
    if v.notna().any():
        add("observed_wind","wind_mean",v.count(),value=[float(v.mean()),2,False])
    g=_numeric(df,G).where(lambda x:x.ge(0))
    if g.notna().any():
        add("ghi","selected_total",g.count(),value=[float(g.sum()/1000),1],unit="kWh/m²")
    p=_numeric(df,P).where(lambda x:x.ge(0))
    if p.notna().any():
        add("rain","selected_total",p.count(),value=[float(p.sum()),1],unit="mm")
    if not monthly and t.notna().any() and w.ge(0).any():
        valid=t.notna()&w.ge(0)
        eligible=t.between(16,26)&w.between(0,9)
        hours=float(eligible.sum())*dt
        add("nv_screen","nv_hours",valid.sum(),value=[hours,1])
        findings.append(finding("nv_note",value=[hours,0]))
    h=_numeric(df,H)
    if not monthly and t.notna().any() and h.notna().any():
        valid=t.notna()&h.notna()
        eligible=t.between(5,24)&h.lt(50)
        hours=float(eligible.sum())*dt
        add("economizer_screen","eco_hours",valid.sum(),value=[hours,1])
    if g.notna().any() and p.notna().any():
        findings.append(finding("solar_rain_note"))
    findings=findings[:5]
    return {"rows":display_records(rows,"en"),"interpretation":findings_text(findings,"en"),
            "records":rows,"findings":findings,"observed_records":n,"interval_hours":dt,"basis":"Monthly" if monthly else "Source subdaily"}

def synthesis_rows(context,locale="en"):
    from .i18n.report_statistics import display_records
    synth=context.get("cross-chapter synthesis",{})
    if not isinstance(synth,dict):return []
    return display_records(synth["records"],locale) if "records" in synth else synth.get("rows",[])

def synthesis_interpretation(context,locale="en"):
    from .i18n.report_statistics import findings_text
    synth=context.get("cross-chapter synthesis",{})
    if not isinstance(synth,dict):return ""
    return findings_text(synth["findings"],locale) if "findings" in synth else str(synth.get("interpretation",""))
