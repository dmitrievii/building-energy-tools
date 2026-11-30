"""E9B shared comparative temperature/moisture results, locale-independent scientific values."""
from dataclasses import replace
import numpy as np
import pandas as pd
import plotly.graph_objects as go
from .comparison import (overlay_monthly_chart,small_multiple_monthly_chart,heatmap_small_multiples,
    difference_heatmap_chart,monthly_box_compare_chart,hdd_cdd_grouped_chart,psychrometric_comparison_chart,
    _project_comparison_frame_to_pressure,MONTH_ORDER)
from .comparison_summary import finite,summary_ledger,ranking_result
from .aggregations import native_interval_hours,calendar_matrix
from .chart_theme import climate_color_map
from .i18n import tr
from .i18n.comparison import msg,shown,number
from .i18n.humidity import psych_option,psych_display
from .i18n.explorer import apply_explorer_display,calendar_label,localize_calendar_ticks
from .i18n.shading_geometry import mark
from .figure_interpretation_contract import bind_figure_interpretation
T="dry_bulb_temperature_c";W="humidity_ratio_g_kg";H="moist_air_enthalpy_kj_kg"
V="wind_speed_m_s"
QUANTITIES={T:"psych.axis_t",W:"psych.axis_d",H:"psych.axis_i",V:"compare.wind_mean"}
def quantity(column,locale):
    return tr(QUANTITIES[column],locale=locale)

def finish(fig,note,locale):
    mark(fig,locale);bind_figure_interpretation(fig,note)
    return fig,note

def series_note(name,values,locale):
    v=pd.to_numeric(pd.Series(np.asarray(values).ravel()),errors="coerce").replace([np.inf,-np.inf],np.nan).dropna()
    if v.empty:return msg("series_empty",locale,name=name)
    return msg("series_range",locale,name=name,count=number(len(v),locale,0),low=number(v.min(),locale,2),high=number(v.max(),locale,2))

def coverage_note(c,column,locale):
    dt=native_interval_hours(c.data);selected=len(c.data)*dt;valid=finite(c.data,column,column in (W,V)).notna().sum()*dt
    return msg("coverage_note",locale,climate=c.display_name,valid=number(valid,locale),selected=number(selected,locale),share=number(100*valid/selected,locale) if selected else msg("unavailable",locale))

def profile_table(climates,column,statistic="mean"):
    out=pd.DataFrame(index=range(1,13))
    for c in climates:
        s=finite(c.data,column,column in (W,V));g=s.groupby(s.index.month)
        out[c.display_name]=g.quantile(.05 if statistic=="p05" else .95) if statistic in ("p05","p95") else g.agg(statistic)
    out.index.name="Month"
    return out

def profile_result(climates,column,statistic,mode,reference,*,locale="en"):
    table=profile_table(climates,column,statistic)
    title=msg("profile_title",locale,quantity=quantity(column,locale),stat=shown(statistic,locale))
    y=quantity(column,locale)
    if mode=="Ranked summary":
        # Rank the selected statistic over all admitted observations, rather than silently reverting to annual mean.
        rows=[];cov=[]
        key={T:"Annual mean T [°C]",W:"Mean humidity ratio [g/kg]",V:"Mean wind speed [m/s]"}[column]
        for c in climates:
            s=finite(c.data,column,column in (W,V));v=s.dropna();dt=native_interval_hours(c.data)
            value=(v.quantile(.05 if statistic=="p05" else .95) if statistic in ("p05","p95") else v.agg(statistic)) if len(v) else np.nan
            rows.append({"Climate":c.display_name,key:value});cov.append({"Climate":c.display_name,"selected_hours":len(s)*dt,key:len(v)*dt})
        # Use a metric-specific localized heading and interpretation rather than an annual-mean label.
        title=msg("ranked_period",locale,quantity=quantity(column,locale),stat=shown(statistic,locale))
        data=pd.DataFrame(rows);data[title]=data.pop(key)
        coverage=pd.DataFrame(cov);coverage[title]=coverage.pop(key)
        fig,note,_=ranking_result(data,title,reference,coverage=coverage,locale=locale)
        return fig,note
    if mode=="Difference to reference":
        table=table.subtract(table[reference],axis=0).drop(columns=[reference])
        title=msg("diff_title",locale,title=title,reference=reference)
        y="Δ K" if column==T else "Δ "+y
    builder=small_multiple_monthly_chart if mode=="Small multiples" else overlay_monthly_chart
    fig=builder(table,title,y)
    fig.update_xaxes(title_text=tr("explorer.month",locale=locale))
    for axis in fig.select_xaxes():
        if axis.ticktext:axis.ticktext=[calendar_label(v,locale) for v in axis.ticktext]
    note=" ".join([msg("month_note",locale),*[series_note(str(k),table[k],locale) for k in table],*[coverage_note(c,column,locale) for c in climates]])
    return finish(fig,note,locale)

def duration_result(climates,column,ascending=False,*,locale="en"):
    fig=go.Figure();colors=climate_color_map([c.display_name for c in climates])
    notes=[msg("duration_note",locale)]
    for c in climates:
        s=finite(c.data,column,column in (W,V)).dropna().sort_values(ascending=ascending);dt=native_interval_hours(c.data)
        fig.add_scatter(x=np.arange(1,len(s)+1)*dt,y=s.to_numpy(),name=c.display_name,mode="lines",line=dict(color=colors[c.display_name]))
        notes.extend([series_note(c.display_name,s,locale),coverage_note(c,column,locale)])
    fig.update_layout(template="plotly_white",title=msg({T:"temp_duration",W:"moist_duration",H:"enthalpy_duration",V:"wind_duration"}[column],locale),xaxis_title=msg("duration_axis",locale),yaxis_title=quantity(column,locale),hovermode="x unified")
    return finish(fig," ".join(notes),locale)

def box_result(climates,column,mode,month,selected,*,locale="en"):
    fig=go.Figure();notes=[msg("distribution",locale)]
    colors=climate_color_map([c.display_name for c in climates])
    if mode=="Compare climates for selected month":
        groups=[(c.display_name,finite(c.data,column,column in (W,V)).loc[c.data.index.month==month],colors[c.display_name]) for c in climates]
        title=msg("temp_box",locale)+" · "+tr(f"calendar.month_{month}_long",locale=locale)
        axis=msg("climate",locale)
    else:
        c=next(c for c in climates if c.display_name==selected)
        groups=[(MONTH_ORDER[m-1],finite(c.data,column,column in (W,V)).loc[c.data.index.month==m],colors[c.display_name]) for m in range(1,13)]
        title=msg("temp_box",locale)+" · "+selected;axis=tr("explorer.month",locale=locale)
    for name,s,color in groups:
        s=s.dropna()
        fig.add_box(x=[name]*len(s),y=s.to_numpy(),name=name,marker_color=color,showlegend=False)
        label=calendar_label(name,locale) if mode!="Compare climates for selected month" else name
        notes.append(msg("box_stats",locale,name=label,median=number(s.median(),locale,2),low=number(s.quantile(.25),locale,2),high=number(s.quantile(.75),locale,2)) if len(s) else msg("series_empty",locale,name=label))
    fig.update_layout(template="plotly_white",title=title,xaxis_title=axis,yaxis_title=quantity(column,locale))
    if mode!="Compare climates for selected month":fig.update_xaxes(tickmode="array",tickvals=MONTH_ORDER,ticktext=[calendar_label(v,locale) for v in MONTH_ORDER])
    return finish(fig," ".join(notes),locale)

def heatmap_result(climates,column,period,*,thresholds=(18.,26.),reference=None,target=None,locale="en"):
    prepared=[]
    for c in climates:
        d=c.data.copy();d[column]=finite(d,column,column in (W,V));prepared.append(replace(c,data=d))
    if target is not None:
        a=next(c for c in prepared if c.display_name==reference);b=next(c for c in prepared if c.display_name==target)
        fig=difference_heatmap_chart(a,b,column,period,msg("diff_pair",locale,quantity=quantity(column,locale),target=target,reference=reference),"Δ K" if column==T else "Δ "+quantity(column,locale))
        names=[target+" − "+reference]
    else:
        fig=heatmap_small_multiples(prepared,column,period,msg("temp_heatmap",locale),quantity(column,locale),temperature_thresholds=thresholds)
        names=[c.display_name for c in prepared]
    note=" ".join([msg("cell_note",locale),*[series_note(name,trace.z,locale) for name,trace in zip(names,fig.data)],*[coverage_note(c,column,locale) for c in prepared]])
    localize_calendar_ticks(fig,locale)
    fig.update_xaxes(title_text=tr("explorer."+period,locale=locale))
    fig.update_yaxes(title_text=tr("explorer.hour",locale=locale))
    for trace in fig.data:trace.hovertemplate=tr("explorer."+period,locale=locale)+": %{x}<br>"+tr("explorer.hour",locale=locale)+": %{y}<br>"+tr("explorer.value",locale=locale)+": %{z:.2f}<extra></extra>"
    return finish(fig,note,locale)

def degree_result(climates,reference,*,locale="en"):
    metrics,cov=summary_ledger(climates);fig=go.Figure();notes=[msg("degree_note",locale)]
    from .chart_theme import HEATING_COLOR,COOLING_COLOR
    for key,color in (("HDD18 [K·h]",HEATING_COLOR),("CDD26 [K·h]",COOLING_COLOR)):
        fig.add_bar(x=metrics.Climate.tolist(),y=metrics[key].tolist(),name=shown(key,locale),marker_color=color)
        notes.append(ranking_result(metrics,key,reference,coverage=cov,locale=locale)[1])
    fig.update_layout(template="plotly_white",title=msg("degree",locale),xaxis_title=msg("climate",locale),yaxis_title="K·h",barmode="group")
    return finish(fig," ".join(notes),locale)

def season_result(climates,heat,cool,*,locale="en"):
    if heat>cool:raise ValueError("Heating base exceeds cooling base")
    matrix=[];notes=[msg("season_note",locale,heat=number(heat,locale),cool=number(cool,locale)),msg("season_pool",locale)]
    # Month-day coordinates preserve calendar alignment even for leap years.
    slots=pd.date_range("2000-01-01","2000-12-31").strftime("%m-%d")
    for c in climates:
        s=finite(c.data,T);dt=native_interval_hours(c.data);daily=s.resample("D").agg(["count","mean"])
        expected=24./dt
        complete=daily["count"].eq(round(expected)) if np.isclose(expected,round(expected)) and s.index.is_unique else pd.Series(False,index=daily.index)
        values=daily["mean"].where(complete)
        # Multiple source years are reduced to a mean of complete daily means per calendar slot.
        values=values.groupby(values.index.strftime("%m-%d")).mean().reindex(slots)
        status=pd.Series(np.nan,index=slots);status.loc[values.notna()]=0.;status.loc[values.lt(heat)]=-1.;status.loc[values.gt(cool)]=1.
        matrix.append(status.to_numpy())
        notes.append(msg("season_count",locale,name=c.display_name,heat=number(status.eq(-1).sum(),locale,0),neutral=number(status.eq(0).sum(),locale,0),cool=number(status.eq(1).sum(),locale,0),unknown=number(status.isna().sum(),locale,0)))
    fig=go.Figure(go.Heatmap(z=np.asarray(matrix),x=list(slots),y=[c.display_name for c in climates],zmin=-1,zmax=1,colorscale=[(0,"#2563eb"),(.2499,"#2563eb"),(.25,"#e5e7eb"),(.7499,"#e5e7eb"),(.75,"#dc2626"),(1,"#dc2626")],colorbar=dict(tickvals=[-1,0,1],ticktext=[msg(k,locale) for k in ("heating","neutral","cooling")])))
    fig.update_layout(template="plotly_white",title=msg("season",locale),xaxis_title=tr("explorer.day",locale=locale),yaxis_title=msg("climate",locale))
    fig.update_xaxes(tickmode="array",tickvals=[f"{m:02d}-01" for m in range(1,13)],ticktext=[tr(f"calendar.month_{m}_short",locale=locale) for m in range(1,13)])
    return finish(fig," ".join(notes),locale)

def psych_result(climates,*,locale="en",**kwargs):
    fig=psychrometric_comparison_chart(climates,**kwargs)
    axes=kwargs.get("chart_type","T-d");rep=kwargs.get("data_display","Climate contour")
    pressure=float(kwargs.get("reference_pressure_pa") or kwargs.get("pressure_pa",101325.))
    notes=[msg("pressure_note",locale,pressure=number(pressure,locale,0))]
    for c in climates:
        projected=_project_comparison_frame_to_pressure(c.data,pressure);w=finite(projected,W,True);v=w[finite(projected,T).notna()&w.notna()&finite(projected,H).notna()]
        notes.append(msg("psych_range",locale,name=c.display_name,hours=number(len(v)*native_interval_hours(c.data),locale),low=number(v.min(),locale,2),high=number(v.max(),locale,2)) if len(v) else msg("series_empty",locale,name=c.display_name))
    notes.append(msg("psych_contour",locale,coverage=number(100*kwargs.get("zone_coverage",.9),locale,0)) if rep=="Climate contour" else msg("grid_note",locale) if rep=="Distribution grid" else msg("psych_points",locale))
    original_names=[str(t.name or "") for t in fig.data]
    fig=psych_display(fig,locale,axes,rep);apply_explorer_display(fig)
    fig.update_layout(title=msg("psych_title",locale,axes=axes,representation=psych_option(rep,locale)),legend_title_text=msg("climate",locale))
    if hasattr(fig.layout,"legend2") and fig.layout.legend2:fig.layout.legend2.title.text=msg("overlay_legend",locale)
    # Dataset names are data, not vocabulary. Localize only the canonical
    # suffix and hover fields; never translate a user-defined climate name.
    import re
    from html import escape
    x_label=tr("psych.axis_d" if axes=="i-d" else "psych.axis_t",locale=locale)
    y_label=tr("psych.axis_i" if axes=="i-d" else "psych.axis_d",locale=locale)
    groups={prefix+c.climate_id:c.display_name for c in climates for prefix in ("grid-","climate-")}
    names={c.display_name for c in climates}
    for trace,original in zip(fig.data,original_names):
        group=str(trace.legendgroup or "")
        name=groups.get(group,original if original in names else None)
        if name is not None:
            suffix=original[len(name):] if original.startswith(name) else ""
            for word,key in ((" density","q1_density"),(" fill","q1_fill"),(" observations","psych_points_label"),(" zone","q1_zone"),(" contour","q1_contour")):
                if suffix.endswith(word):
                    suffix=suffix[:-len(word)]+" "+msg(key,locale)
                    break
            trace.name=name+suffix
            hover=str(trace.hovertemplate or "")
            if group.startswith("grid-") and hover:
                fields=hover.partition("<br>")[2]
                for a,b in (("Temperature bin:",msg("temperature_bin",locale)+":"),("RH bin:",msg("rh_bin",locale)+":"),("Hours:",tr("explorer.hours",locale=locale)+":")):
                    fields=fields.replace(a,b)
                trace.hovertemplate=escape(name)+"<br>"+fields
            elif hover and "x: %{x" in hover and "y: %{y" in hover:
                trace.hovertemplate=escape(name)+"<br>"+x_label+": %{x:.2f}<br>"+y_label+": %{y:.2f}<extra></extra>"
        elif group=="Heat index":
            trace.name=original.replace("Heat index",msg("q1_heat_index",locale),1)
            if trace.hovertemplate:trace.hovertemplate=str(trace.hovertemplate).replace("Heat index",msg("q1_heat_index",locale),1)
    return finish(fig," ".join(notes),locale)
