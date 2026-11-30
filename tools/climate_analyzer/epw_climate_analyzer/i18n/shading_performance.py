"""E8B structured irradiation/shading display, never altering source arrays."""
from .translator import tr
from .shading_geometry import n,mark
from .explorer import calendar_label
from .solar import label as solar_label
from .wind import compass_label
from ..temporal_filtering import time_basis,CALENDAR_PROFILE
from ..aggregations import native_interval_hours,period_total_series
import numpy as np
import pandas as pd

def msg(key,locale="en",**values):
    return tr("shading.performance."+key,locale=locale,**values)

def month_display(value,locale):
    return calendar_label(str(value),locale)

def monthly_display(fig,locale):
    from .chart_identity import freeze_chart_identity
    freeze_chart_identity(fig)
    names={"Unshaded total":"unshaded","Shaded total (direct-only)":"shaded","Intercepted direct":"intercepted"}
    if locale!="en":
        fig.layout.title.text=msg("title",locale)
        fig.layout.xaxis.title.text=tr("solar.period_axis",locale=locale)
        fig.layout.yaxis.title.text=tr("solar.irradiation_axis",locale=locale)
        raw=list(fig.data[0].x)
        fig.update_xaxes(tickmode="array",tickvals=raw,ticktext=[month_display(v,locale) for v in raw])
        for trace in fig.data:trace.name=msg(names[trace.name],locale)
    return mark(fig,locale)

def ledger_note(ledger,df,geometry,locale,cold,hot):
    from ..shading_findings import _valid
    if ledger is None or ledger.empty:return msg("no_paired",locale)
    total=_valid(ledger,"Unshaded total");direct=_valid(ledger,"Unshaded direct");blocked=_valid(ledger,"Intercepted direct")
    known=total.notna()&direct.notna()&blocked.notna()
    if not known.any():return msg("no_paired",locale)
    t,d,b=[float(s[known].sum()/1000.) for s in (total,direct,blocked)]
    def f(x,dec=1):return n(x,locale,dec,True)
    az=n((geometry or {}).get("facade",180.),locale,0)
    parts=[msg("ledger_base",locale,az=az,total=f(t),direct=f(d),blocked=f(b),remaining=f(t-b)),
           msg("share",locale,share=f(100*b/d)) if d>0 else msg("zero_direct",locale)]
    dt=native_interval_hours(df)
    parts.append(msg("duration",locale,count=f(int(known.sum()),0),valid=f(known.sum()*dt),selected=f(len(df)*dt)))
    if isinstance(ledger.index,pd.DatetimeIndex):
        monthly=blocked[known].resample("MS").sum(min_count=1).dropna()/1000.
        if not monthly.empty and monthly.max()>0:
            m=monthly.idxmax();parts.append(msg("peak",locale,month=calendar_label(m.strftime("%B %Y"),locale),value=f(monthly.loc[m])))
        if time_basis(df)==CALENDAR_PROFILE:parts.append(msg("profile",locale))
        temp=_valid(df,"dry_bulb_temperature_c").reindex(ledger.index)
        paired=known&temp.notna()
        hot_energy=float(blocked[paired&temp.gt(hot)].sum()/1000.)
        cold_energy=float(blocked[paired&temp.lt(cold)].sum()/1000.)
        unknown=float(blocked[known&temp.isna()].sum()/1000.)
        parts.append(msg("thermal",locale,hot_energy=f(hot_energy),cold_energy=f(cold_energy),hot=n(hot,locale,0 if float(hot).is_integer() else 1),cold=n(cold,locale,0 if float(cold).is_integer() else 1),unknown=f(unknown)))
        if paired.any():parts.append(msg("warm" if hot_energy>cold_energy else "cool" if cold_energy>hot_energy else "equal",locale))
    parts.append(msg("boundary",locale))
    return " ".join(parts)

def orientation_display(fig,table,cold,hot,locale):
    from .chart_identity import freeze_chart_identity
    freeze_chart_identity(fig)
    if locale!="en" and len(fig.data):
        labels=[msg("cold_class",locale,cold=n(cold,locale,0 if float(cold).is_integer() else 1)),msg("mid_class",locale,cold=n(cold,locale,0 if float(cold).is_integer() else 1),hot=n(hot,locale,0 if float(hot).is_integer() else 1)),msg("hot_class",locale,hot=n(hot,locale,0 if float(hot).is_integer() else 1)),msg("unknown",locale)]
        for trace,label in zip(fig.data,labels):trace.name=label
        directions=table.direction.tolist()
        fig.update_xaxes(tickmode="array",tickvals=directions,ticktext=[compass_label(v,locale) for v in directions],title_text=msg("orient_axis",locale))
        fig.update_yaxes(title_text=msg("table_intercepted",locale))
        fig.layout.title.text=msg("orient_title",locale)
    return mark(fig,locale)

def orientation_note(table,cold,hot,locale):
    if table is None or table.empty:return msg("no_paired",locale)
    def f(x,dec=1):return n(x,locale,dec,True)
    parts=[msg("orientation_intro",locale)]
    for column,key,none,params in (
        ("intercepted_direct_kwh_m2","orient_total","none_total",{}),
        ("hot_intercepted_kwh_m2","orient_hot","none_hot",{"hot":n(hot,locale,0 if float(hot).is_integer() else 1)}),
        ("cold_intercepted_kwh_m2","orient_cold","none_cold",{"cold":n(cold,locale,0 if float(cold).is_integer() else 1)})):
        maximum=float(table[column].max())
        if maximum<=0:parts.append(msg(none,locale));continue
        dirs=", ".join(solar_label(x,locale) for x in table.loc[table[column].eq(maximum),"orientation"])
        parts.append(msg(key,locale,value=f(maximum),directions=dirs,**params))
    parts.append(msg("orient_coverage",locale,count=f(len(table),0),low=f(table.valid_intervals.min(),0),high=f(table.valid_intervals.max(),0)))
    parts.extend([msg("orient_scope",locale),msg("boundary",locale)])
    return " ".join(parts)

def orientation_table_display(table,locale):
    out=table.copy()
    out["orientation"]=out["orientation"].map(lambda v:solar_label(v,locale))
    out["direction"]=out["direction"].map(lambda v:compass_label(v,locale))
    keys={"orientation":"table_orientation","direction":"table_direction","azimuth_deg":"table_az","unshaded_total_kwh_m2":"table_total","incident_direct_kwh_m2":"table_direct","intercepted_direct_kwh_m2":"table_intercepted","direct_reduction_pct":"table_share","cold_intercepted_kwh_m2":"table_cold","intermediate_intercepted_kwh_m2":"table_mid","hot_intercepted_kwh_m2":"table_hot","unknown_temperature_intercepted_kwh_m2":"table_unknown","valid_intervals":"table_valid"}
    return out.rename(columns={k:msg(v,locale) for k,v in keys.items()})
