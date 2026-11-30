"""E9A active comparison summary and quality authority; selected observed records only.

Legacy comparison helpers remain available to other routes until individually
reconciled. Canonical existing column identifiers retained for CSV compatibility.
"""
from __future__ import annotations
import numpy as np
import pandas as pd
import plotly.graph_objects as go
from .aggregations import native_interval_hours
from .decisions import passive_strategy_table
from .chart_theme import semantic_color_from_text
from .i18n.comparison import msg,shown,number
from .i18n.shading_geometry import mark
from .figure_interpretation_contract import bind_figure_interpretation

QUALITY_FIELDS=("dry_bulb_temperature_c","relative_humidity_pct","global_horizontal_radiation_wh_m2","direct_normal_radiation_wh_m2","diffuse_horizontal_radiation_wh_m2","wind_speed_m_s","wind_direction_deg")
STRATEGIES={"Comfort hours [h]":"Comfort without conditioning","Natural ventilation hours [h]":"Natural ventilation","Night flushing hours [h]":"Night flushing","Shading indicator hours [h]":"Solar shading likely useful","Economizer hours [h]":"Air-side economizer","Dehumidification hours [h]":"Dehumidification likely useful","Humidification hours [h]":"Humidification likely useful"}

def finite(df,column,nonnegative=False):
    s=pd.to_numeric(df[column],errors="coerce").replace([np.inf,-np.inf],np.nan) if column in df else pd.Series(np.nan,index=df.index,dtype=float)
    return s.where(s.ge(0)) if nonnegative else s

def validate_names(climates):
    names=[c.display_name for c in climates]
    return all(isinstance(n,str) and n.strip() for n in names) and len({n.strip() for n in names})==len(names)

def summary_ledger(climates):
    """Return canonical metric table and per-metric valid-duration matrix."""
    rows=[];coverage=[]
    for c in climates:
        df=c.data;dt=native_interval_hours(df);selected=len(df)*dt
        location=c.epw.location
        row={"Climate":c.display_name,"City":location.city,"Country":location.country,"Latitude [deg]":location.latitude,"Longitude [deg]":location.longitude,"Elevation [m]":location.elevation_m}
        cov={"Climate":c.display_name,"selected_hours":selected}
        def put(key,value,valid):
            row[key]=float(value) if pd.notna(value) else np.nan
            cov[key]=float(valid)
        def statistic(key,s,func):
            put(key,func(s.dropna()) if s.notna().any() else np.nan,s.notna().sum()*dt)
        t=finite(df,"dry_bulb_temperature_c")
        d=finite(df,"humidity_ratio_g_kg",True)
        wind=finite(df,"wind_speed_m_s",True)
        for key,fn in (("Annual mean T [°C]",lambda s:s.mean()),("Annual min T [°C]",lambda s:s.min()),("Annual max T [°C]",lambda s:s.max()),("T P01 [°C]",lambda s:s.quantile(.01)),("T P99 [°C]",lambda s:s.quantile(.99)),("HDD18 [K·h]",lambda s:(18.-s).clip(lower=0).sum()*dt),("CDD26 [K·h]",lambda s:(s-26.).clip(lower=0).sum()*dt),("Frost hours [h]",lambda s:s.lt(0.).sum()*dt),("Hot hours >30 °C [h]",lambda s:s.gt(30.).sum()*dt)):
            statistic(key,t,fn)
        # Complete 24-hour EPW days only; partial day/hour filters cannot
        # establish a daily minimum. No fabricated observations.
        n=24./dt
        day=t.resample("D").agg(["count","min"])
        complete=day["count"].eq(round(n)) if np.isclose(n,round(n)) and t.index.is_unique else pd.Series(False,index=day.index)
        put("Tropical nights [d]",day.loc[complete,"min"].gt(20.).sum() if complete.any() else np.nan,complete.sum()*24.)
        for key,fn in (("Mean humidity ratio [g/kg]",lambda s:s.mean()),("Humidity ratio P95 [g/kg]",lambda s:s.quantile(.95)),("Hours d >10 g/kg [h]",lambda s:s.gt(10.).sum()*dt),("Hours d <3 g/kg [h]",lambda s:s.lt(3.).sum()*dt)):
            statistic(key,d,fn)
        statistic("Enthalpy P95 [kJ/kg]",finite(df,"moist_air_enthalpy_kj_kg"),lambda s:s.quantile(.95))
        statistic("Maximum wet-bulb [°C]",finite(df,"wet_bulb_temperature_c"),lambda s:s.max())
        g=finite(df,"global_horizontal_radiation_wh_m2",True);di=finite(df,"direct_normal_radiation_wh_m2",True);dh=finite(df,"diffuse_horizontal_radiation_wh_m2",True)
        for key,s in (("Annual GHI [kWh/m²]",g),("Annual DNI [kWh/m²]",di),("Annual DHI [kWh/m²]",dh)):
            statistic(key,s,lambda v:v.sum()/1000.)
        paired=g.notna()&dh.notna()
        total=g[paired].sum()
        put("Diffuse share [%]",100.*dh[paired].sum()/total if total>0 else np.nan,paired.sum()*dt)
        for key,fn in (("Mean wind speed [m/s]",lambda s:s.mean()),("Wind speed P95 [m/s]",lambda s:s.quantile(.95)),("Calm hours <1 m/s [h]",lambda s:s.lt(1.).sum()*dt),("Strong wind hours >8 m/s [h]",lambda s:s.gt(8.).sum()*dt)):
            statistic(key,wind,fn)
        passive=passive_strategy_table(df).set_index("strategy")
        for key,strategy in STRATEGIES.items():
            put(key,passive.loc[strategy,"hours"] if strategy in passive.index else np.nan,passive.loc[strategy,"valid_hours"] if strategy in passive.index else 0.)
        row["Data-quality issue count"]=len(c.issues)
        row["Data-quality error count"]=sum(i.severity=="error" for i in c.issues)
        rows.append(row);coverage.append(cov)
    return pd.DataFrame(rows),pd.DataFrame(coverage)

def quality_table(climates):
    rows=[]
    for c in climates:
        df=c.data
        row={"Climate":c.display_name,"Rows":len(df),"Diagnostic issues":len(c.issues)}
        for column in QUALITY_FIELDS:
            row["Missing "+column]=int(finite(df,column).isna().sum())
        rows.append(row)
    return pd.DataFrame(rows)

def coverage_table(coverage,metric):
    if metric not in coverage:return None
    data=coverage[["Climate","selected_hours",metric]].rename(columns={metric:"valid_hours"}).copy()
    data["coverage_pct"]=100.*data.valid_hours/data.selected_hours.replace(0,np.nan)
    return data

def ranking_result(table,metric,reference,*,coverage=None,quality=False,locale="en"):
    if metric not in table or "Climate" not in table:raise ValueError("Unknown comparison metric")
    values=pd.to_numeric(table[metric],errors="coerce").replace([np.inf,-np.inf],np.nan)
    data=table[["Climate"]].assign(value=values).dropna(subset=["value"]).sort_values("value",kind="stable")
    label=shown(metric,locale); climate_label=shown("Climate",locale)
    unit=label.rpartition(" [")[2].removesuffix("]") if " [" in label else ""
    def v(x,delta=False):
        u=("K" if unit=="°C" else msg("pp",locale) if unit=="%" else unit) if delta else unit
        return (("+" if delta and x>0 else "")+number(x,locale,1 if unit else 0)+" "+u).strip()
    if data.empty:note=msg("no_values",locale,metric=label)
    else:
        lo,hi=data.value.min(),data.value.max()
        if lo==hi:note=msg("equal",locale,metric=label,count=number(len(data),locale,0),value=v(lo))
        else:note=msg("range",locale,metric=label,low=v(lo),high=v(hi),low_names=", ".join(data.loc[data.value.eq(lo),"Climate"]),high_names=", ".join(data.loc[data.value.eq(hi),"Climate"]))
        base=data.loc[data.Climate.eq(reference),"value"]
        others=data.loc[~data.Climate.eq(reference)]
        if base.empty:note+=" "+msg("ref_missing",locale)
        elif not others.empty:
            delta=others.value-float(base.iloc[0]);largest=delta.abs().max()
            ties=others.loc[delta.abs().eq(largest),"Climate"]
            # Opposite signed ties are kept separately, never report an arbitrary sign.
            pieces=[]
            for signed in sorted(set(delta.loc[delta.abs().eq(largest)].tolist())):
                names=", ".join(others.loc[delta.eq(signed),"Climate"])
                pieces.append(msg("ref_delta",locale,reference=reference,value=v(float(base.iloc[0])),delta=v(signed,True),names=names))
            note+=" "+" ".join(pieces)
    note+=" "+msg("quality_scope" if quality else "selected_scope",locale)
    cov=coverage_table(coverage,metric) if coverage is not None else None
    if cov is not None:
        for row in cov.itertuples(index=False):
            note+=" "+msg("coverage_note",locale,climate=row.Climate,valid=number(row.valid_hours,locale),selected=number(row.selected_hours,locale),share=number(row.coverage_pct,locale) if pd.notna(row.coverage_pct) else msg("unavailable",locale))
    elif not quality:note+=" "+msg("not_applicable",locale)
    fig=go.Figure(go.Bar(x=data.value.tolist(),y=data.Climate.tolist(),orientation="h",marker_color=semantic_color_from_text(metric),hovertemplate="%{y}<br>"+label+": %{x:,.2f}<extra></extra>"))
    fig.update_layout(template="plotly_white",title=msg("quality_title" if quality else "rank_title",locale,metric=label),xaxis_title=label,yaxis_title=climate_label,margin=dict(l=40,r=20,t=70,b=45))
    mark(fig,locale);bind_figure_interpretation(fig,note)
    return fig,note,cov
