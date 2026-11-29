"""E7-Q1 independent multi-climate strategy duration and ranking presentation."""
from __future__ import annotations
import numpy as np
import pandas as pd
import plotly.graph_objects as go
from .aggregations import native_interval_hours
from .decisions import passive_strategy_table,PASSIVE_LABELS
from .chart_theme import PASSIVE_STRATEGY_COLORS,semantic_color_from_text
from .i18n import tr,format_number
from .i18n.passive import msg as pm,shown,table_display,note as passive_note
from .i18n.temperature_specific import mark_specific

METRICS={"hdd":None,"cdd":None,"econ":"Air-side economizer","dehum":"Dehumidification likely useful","humid":"Humidification likely useful","shade":"Solar shading likely useful"}
def msg(key,locale,**values):return tr("passive_compare."+key,locale=locale,**values)
def n(v,locale):return format_number(float(v),locale=locale,decimals=1,grouping=True)

def grouped_result(climates,*,locale="en"):
    tables=[];notes=[msg("overlap",locale),msg("selected",locale)]
    for climate in climates:
        tab=passive_strategy_table(climate.data)
        notes.append(climate.display_name+": "+passive_note(climate.data,tab,locale))
        tab.insert(0,"Climate",climate.display_name);tables.append(tab)
    full=pd.concat(tables,ignore_index=True) if tables else pd.DataFrame()
    fig=go.Figure()
    for strategy in PASSIVE_LABELS:
        if full.empty:break
        sub=full.loc[full.strategy==strategy]
        if sub.empty:continue
        fig.add_bar(x=sub.Climate.tolist(),y=sub.hours.tolist(),name=strategy,
                    marker_color=PASSIVE_STRATEGY_COLORS[strategy],
                    customdata=sub[["valid_hours","unknown_hours","selected_hours","coverage_pct"]].to_numpy(),
                    hovertemplate="%{x}<br>"+shown(strategy,locale)+"<br>"+pm("hours",locale)+": %{y:,.1f}<br>"+pm("valid",locale)+": %{customdata[0]:,.1f}<br>"+pm("unknown",locale)+": %{customdata[1]:,.1f}<br>"+pm("selected",locale)+": %{customdata[2]:,.1f}<br>"+pm("coverage",locale)+": %{customdata[3]:.1f}<extra></extra>")
    fig.update_layout(template="plotly_white",title=msg("grouped","en"),barmode="group",
                      xaxis_title="Climate",yaxis_title="Hours",legend_title_text="Strategy")
    fig=mark_specific(fig,locale=locale,title_key="passive_compare.grouped",names={s:shown(s,locale) for s in PASSIVE_LABELS},
                      labels={"Climate":msg("climate",locale),"Hours":pm("hours",locale),"Strategy":pm("strategy",locale)})
    fig.update_xaxes(title_text=msg("climate",locale));fig.update_yaxes(title_text=pm("hours",locale))
    fig.update_layout(legend_title_text=pm("strategy",locale))
    return fig," ".join(notes),table_display(full,locale).rename(columns={"Climate":msg("climate",locale)})

def ranking_ledger(climates,metric):
    if metric not in METRICS:raise ValueError("Unknown metric")
    rows=[]
    for climate in climates:
        df=climate.data;dt=native_interval_hours(df);selected=len(df)*dt
        if metric in ("hdd","cdd"):
            t=pd.to_numeric(df.get("dry_bulb_temperature_c",pd.Series(np.nan,index=df.index)),errors="coerce").replace([np.inf,-np.inf],np.nan)
            valid=float(t.notna().sum())*dt
            differences=(18.-t).clip(lower=0) if metric=="hdd" else (t-26.).clip(lower=0)
            value=float(differences.sum(min_count=1))*dt if valid else np.nan
        else:
            tab=passive_strategy_table(df)
            match=tab.loc[tab.strategy==METRICS[metric]]
            value=float(match.hours.iloc[0]) if not match.empty else np.nan
            valid=float(match.valid_hours.iloc[0]) if not match.empty else 0.
        rows.append(dict(Climate=climate.display_name,value=value,valid_hours=valid,unknown_hours=selected-valid,selected_hours=selected,coverage_pct=100.*valid/selected if selected else np.nan))
    return pd.DataFrame(rows,columns=["Climate","value","valid_hours","unknown_hours","selected_hours","coverage_pct"])

def ranking_result(climates,metric,*,locale="en"):
    tab=ranking_ledger(climates,metric)
    data=tab.sort_values("value",kind="stable",na_position="last")
    unit="K·h" if metric in ("hdd","cdd") else "h"
    label=msg(metric,locale);canonical=msg(metric,"en")
    fig=go.Figure(go.Bar(x=data.value.tolist(),y=data.Climate.tolist(),orientation="h",
        marker_color=semantic_color_from_text(canonical),
        customdata=data[["valid_hours","unknown_hours","selected_hours","coverage_pct"]].to_numpy(),
        hovertemplate="%{y}<br>"+label+": %{x:,.1f}<br>"+pm("valid",locale)+": %{customdata[0]:,.1f}<br>"+pm("unknown",locale)+": %{customdata[1]:,.1f}<br>"+pm("selected",locale)+": %{customdata[2]:,.1f}<extra></extra>"))
    fig.update_layout(template="plotly_white",title=canonical,xaxis_title=canonical,yaxis_title="Climate")
    fig=mark_specific(fig,locale=locale,title_key="passive_compare."+metric,labels={canonical:label,"Climate":msg("climate",locale)})
    notes=[msg("selected",locale)]
    if metric in ("hdd","cdd"):notes.extend([msg("degree_rule",locale),tr("screen.degree_boundary",locale=locale)])
    else:notes.append(tr("screen.scope",locale=locale))
    for row in tab.itertuples(index=False):
        value=n(row.value,locale)+" "+unit if np.isfinite(row.value) else msg("unavailable",locale)
        notes.append(msg("result",locale,climate=row.Climate,value=value,valid=n(row.valid_hours,locale),unknown=n(row.unknown_hours,locale),selected=n(row.selected_hours,locale)))
    return fig," ".join(notes),table_display(tab,locale).rename(columns={"Climate":msg("climate",locale),"value":label})
