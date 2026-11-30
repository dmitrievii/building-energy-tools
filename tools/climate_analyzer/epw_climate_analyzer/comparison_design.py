"""E9D comparison-only adapters; physical screens remain in decisions."""
from dataclasses import replace
import json
import numpy as np
import pandas as pd
import plotly.graph_objects as go
from .aggregations import native_interval_hours
from .decisions import natural_ventilation_condition, _passive_strategy_masks
from .comparison_summary import finite, summary_ledger, STRATEGIES
from .comparison import overlay_monthly_chart, small_multiple_monthly_chart, heatmap_small_multiples, difference_heatmap_chart
from .comparison_profiles import finish, series_note, coverage_note
from .i18n import tr
from .i18n.comparison import msg, shown, number
from .i18n.explorer import calendar_label, localize_calendar_ticks

T="dry_bulb_temperature_c"; W="humidity_ratio_g_kg"; G="global_horizontal_radiation_wh_m2"
VARIABLES={"quantity.dry_bulb":(T,"K"),"psych.axis_d":(W,"g/kg"),"psych.axis_i":("moist_air_enthalpy_kj_kg","kJ/kg"),"compare.ghi":(G,"kWh/m²"),"quantity.wind_speed":("wind_speed_m_s","m/s"),"quantity.relative_humidity":("relative_humidity_pct","pp")}

def nv_mask(df,low=16.,high=26.,moist=9.,night=False):
    if low>high:raise ValueError("Invalid temperature bounds")
    if night:
        return _passive_strategy_masks(df).get("Night flushing",pd.Series(pd.NA,index=df.index,dtype="boolean"))
    t=finite(df,T);w=finite(df,W,True)
    clean=pd.DataFrame({T:t,W:w},index=df.index)
    return natural_ventilation_condition(clean,t_min_c=low,t_max_c=high,d_max_g_kg=moist).astype("boolean").where(t.notna()&w.notna(),pd.NA)

def duration_ledger(climates,low=16.,high=26.,moist=9.,night=False,monthly=False):
    rows=[]
    for c in climates:
        mask=nv_mask(c.data,low,high,moist,night)
        dt=native_interval_hours(c.data)
        groups=[(m,mask[mask.index.month==m]) for m in range(1,13)] if monthly else [(None,mask)]
        for m,s in groups:
            selected=len(s)*dt;valid=s.notna().sum()*dt
            rows.append(dict(Climate=c.display_name,Month=m,hours=float(s.fillna(False).sum())*dt if valid else np.nan,valid_hours=valid,unknown_hours=selected-valid,selected_hours=selected,coverage_pct=100*valid/selected if selected else np.nan))
    return pd.DataFrame(rows)

def ledger_notes(table,locale):
    return [msg("d9_ledger",locale,name=r.Climate,value=number(r.hours,locale) if pd.notna(r.hours) else msg("unavailable",locale),valid=number(r.valid_hours,locale),unknown=number(r.unknown_hours,locale),selected=number(r.selected_hours,locale)) for r in table.itertuples(index=False)]

def monthly_chart(table,title,unit,mode,reference,locale):
    if mode=="Difference to reference":
        table=table.subtract(table[reference],axis=0).drop(columns=[reference])
        title=msg("diff_title",locale,title=title,reference=reference);unit="Δ "+unit
    fig=(small_multiple_monthly_chart if mode=="Small multiples" else overlay_monthly_chart)(table,title,unit)
    fig.update_xaxes(title_text=tr("explorer.month",locale=locale))
    for axis in fig.select_xaxes():
        if axis.ticktext:axis.ticktext=[calendar_label(v,locale) for v in axis.ticktext]
    for trace in fig.data:trace.hovertemplate="%{x}<br>%{y:.2f} "+unit+"<extra>%{fullData.name}</extra>"
    return fig,table

def nv_result(climates,view,reference,mode="Overlay",*,low=16.,high=26.,moist=9.,target=None,locale="en"):
    night=view=="night"
    annual=duration_ledger(climates,low,high,moist,night)
    notes=[msg("d9_night" if night else "d9_nv",locale,**({} if night else dict(low=number(low,locale),high=number(high,locale),moist=number(moist,locale)))),msg("selected_scope",locale),*ledger_notes(annual,locale)]
    title=msg({"monthly":"d9_monthly","night":"d9_night_monthly","heatmap":"d9_heat","difference":"d9_diff_heat","ranking":"d9_rank"}[view],locale)
    table=annual
    if view in ("monthly","night"):
        table=duration_ledger(climates,low,high,moist,night,monthly=True)
        wide=table.pivot(index="Month",columns="Climate",values="hours").reindex(columns=[c.display_name for c in climates])
        if mode=="Ranked summary":mode="Overlay"
        fig,wide=monthly_chart(wide,title,"h",mode,reference,locale)
        notes.extend(series_note(k,wide[k],locale) for k in wide)
    elif view=="ranking":
        fig=go.Figure(go.Bar(x=annual.hours.tolist(),y=annual.Climate.tolist(),orientation="h"))
        fig.update_layout(title=title,xaxis_title="h",yaxis_title=msg("climate",locale))
    else:
        prepared=[]
        for c in climates:
            d=c.data.copy();d["nv"]=nv_mask(d,low,high,moist).astype(float);prepared.append(replace(c,data=d))
        if view=="difference":
            a=next(c for c in prepared if c.display_name==reference);b=next(c for c in prepared if c.display_name==target)
            fig=difference_heatmap_chart(a,b,"nv","day",title+" · "+target+" − "+reference,"Δ 0–1")
            fig.update_coloraxes(cmin=-1,cmax=1)
        else:
            fig=heatmap_small_multiples(prepared,"nv","day",title,"0–1")
        notes.append(msg("cell_note",locale))
        localize_heat(fig,"day",locale)
    return (*finish(fig," ".join(notes),locale),table)

def localize_heat(fig,period,locale):
    localize_calendar_ticks(fig,locale)
    x=tr("explorer."+period,locale=locale);y=tr("explorer.hour",locale=locale)
    fig.update_xaxes(title_text=x);fig.update_yaxes(title_text=y)
    for trace in fig.data:trace.hovertemplate=x+": %{x}<br>"+y+": %{y}<br>%{z:.2f}<extra></extra>"

def difference_ledger(climates,reference):
    table,cov=summary_ledger(climates)
    metrics=[k for k in cov.columns if k not in ("Climate","selected_hours")]
    ref=table.set_index("Climate").loc[reference];rc=cov.set_index("Climate").loc[reference]
    rows=[]
    for c in climates:
        if c.display_name==reference:continue
        row=table.set_index("Climate").loc[c.display_name];cv=cov.set_index("Climate").loc[c.display_name]
        for k in metrics:
            rows.append(dict(Climate=c.display_name,metric=k,value=row[k],reference_value=ref[k],delta=row[k]-ref[k],valid_hours=cv[k],reference_valid_hours=rc[k],selected_hours=cv.selected_hours,reference_selected_hours=rc.selected_hours))
    return pd.DataFrame(rows)

def difference_result(climates,key,reference,target,period=None,*,locale="en"):
    column,unit=VARIABLES[key];names=[reference,target]
    selected=[next(c for c in climates if c.display_name==n) for n in names]
    title=msg("diff_pair",locale,quantity=tr(key,locale=locale),target=target,reference=reference)
    notes=[msg("selected_scope",locale)]
    prepared=[];wide=pd.DataFrame(index=range(1,13))
    for c in selected:
        d=c.data.copy();s=finite(d,column,column in (W,G,"wind_speed_m_s","relative_humidity_pct"))
        if column=="relative_humidity_pct":s=s.where(s.le(100))
        d[column]=s
        if column==G and period:d[column]=s/native_interval_hours(d)
        prepared.append(replace(c,data=d))
        dt=native_interval_hours(d);valid=s.notna().sum()*dt
        notes.append(msg("coverage_note",locale,climate=c.display_name,valid=number(valid,locale),selected=number(len(d)*dt,locale),share=number(100*valid/len(d)/dt,locale) if len(d) else msg("unavailable",locale)))
        grouped=s.groupby(s.index.month)
        wide[c.display_name]=grouped.sum(min_count=1)/1000 if column==G else grouped.mean()
    if period:
        if column==G:unit="W/m²"
        fig=difference_heatmap_chart(*prepared,column,period,title,"Δ "+unit)
        localize_heat(fig,period,locale)
        notes.append(msg("cell_note",locale));notes.append(series_note(target+" − "+reference,fig.data[0].z,locale))
    else:
        fig,wide=monthly_chart(wide,title,unit,"Difference to reference",reference,locale)
        notes.append(msg("month_note",locale));notes.append(series_note(target+" − "+reference,wide[target],locale))
    return finish(fig," ".join(notes),locale)

def nv_rank_result(climates,metric,reference,*,low=16.,high=26.,moist=9.,locale="en"):
    from .comparison_summary import ranking_result
    if metric=="Natural ventilation hours [h]":
        return nv_result(climates,"ranking",reference,low=low,high=high,moist=moist,locale=locale)
    data,cov=summary_ledger(climates)
    fig,note,table=ranking_result(data,metric,reference,coverage=cov,locale=locale)
    table=table.merge(data[["Climate",metric]].rename(columns={metric:"hours"}),on="Climate")
    table["unknown_hours"]=table.selected_hours-table.valid_hours
    return fig,note,table

def difference_matrix_result(climates,reference,*,locale="en"):
    table=difference_ledger(climates,reference)
    labels=["climate","d9_metric","d9_value","d9_ref_value","d9_delta","valid_hours","d9_ref_valid","selected_hours","d9_ref_selected"]
    columns=[table.Climate.tolist(),[shown(v,locale) for v in table.metric]]
    for key in ("value","reference_value","delta","valid_hours","reference_valid_hours","selected_hours","reference_selected_hours"):
        columns.append([number(v,locale,2) if pd.notna(v) else msg("unavailable",locale) for v in table[key]])
    fig=go.Figure(go.Table(header=dict(values=[msg(k,locale) for k in labels]),cells=dict(values=columns,align=["left","left"]+["right"]*7,height=24)))
    canonical=json.loads(table.to_json(orient="split",double_precision=15))
    fig.update_layout(title=msg("d9_diff_matrix",locale),height=max(400,100+len(table)*24),meta={"comparison_reference_matrix":canonical})
    note=msg("d9_matrix_note",locale)+" "+msg("selected_scope",locale)
    return finish(fig,note,locale)
