"""Shared site, sky and daylight figures for interactive and report paths."""
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from .chart_theme import metric_color,semantic_color_from_text
from .daylight import daily_daylight_table,monthly_daylight_sunshine_summary
from .extended_visualization import daylight_envelope,sunshine_hour_heatmap,sky_distribution,occurrence_figure
from .sky_findings import TOTAL,GLOBAL,SUN,sky_figure_interpretation,sky_light_table,sky_joint_interpretation,illuminance_availability_figure
from .i18n.sky import display,context,msg,label,quantity,threshold

def daylight_analysis(df,latitude,view="Sunrise–sunset envelope",locale="en"):
    if view=="Sunrise–sunset envelope":
        fig=daylight_envelope(df.index,float(latitude));key="envelope_title"
    elif view=="Daily series":
        table=daily_daylight_table(pd.DatetimeIndex(df.index),float(latitude))
        fig=px.line(table.reset_index(),x="date",y="daylight_duration_h",title="Astronomical daylight duration",color_discrete_sequence=[metric_color("daylight_duration_h")])
        fig.update_layout(template="plotly_white",xaxis_title="Date",yaxis_title="Daylight duration [h]");key="daylight"
    else:
        summary=monthly_daylight_sunshine_summary(df,float(latitude))
        columns=["mean_daylight_h"]+(["mean_sunshine_h"] if "mean_sunshine_h" in summary else [])
        long=summary.melt(id_vars=["month"],value_vars=columns,var_name="series",value_name="hours")
        long["series"]=long.series.map({"mean_daylight_h":"Astronomical daylight","mean_sunshine_h":"Measured sunshine"})
        fig=px.line(long,x="month",y="hours",color="series",markers=True,title="Monthly daylight and sunshine",color_discrete_map={"Astronomical daylight":metric_color("daylight_duration_h"),"Measured sunshine":metric_color(SUN)})
        fig.update_layout(template="plotly_white",xaxis_title="Month",yaxis_title="Mean duration per represented day [h]",legend_title="");key="monthly"
    note=sky_figure_interpretation(df,fig,"daylight",latitude=latitude,locale=locale)
    if view=="Monthly daylight and sunshine" and "mean_sunshine_h" in summary:
        note+=" "+sky_figure_interpretation(df,fig,"relative_sunshine",latitude=latitude,locale=locale)
    return display(fig,locale,key),note

def relative_analysis(df,latitude,locale="en"):
    summary=monthly_daylight_sunshine_summary(df,float(latitude))
    if "relative_sunshine_pct" not in summary:raise ValueError(msg("ratio_missing",locale))
    import numpy as np
    data=summary.loc[np.isfinite(summary.relative_sunshine_pct)]
    if data.empty:raise ValueError(msg("ratio_missing",locale))
    fig=px.bar(data,x="month",y="relative_sunshine_pct",title="Measured sunshine as share of astronomical daylight",color_discrete_sequence=[metric_color("relative_sunshine_pct")])
    fig.update_layout(template="plotly_white",xaxis_title="Month",yaxis_title="Relative sunshine duration [%]")
    return display(fig,locale,"ratio_title"),sky_figure_interpretation(df,fig,"relative_sunshine",latitude=latitude,locale=locale)

def sunshine_analysis(df,locale="en"):
    fig=sunshine_hour_heatmap(df)
    return display(fig,locale,"sunshine_heatmap"),sky_figure_interpretation(df,fig,"sunshine_heatmap",locale=locale)

def conditions_analysis(df,column=TOTAL,locale="en"):
    table=sky_distribution(df,column);table.columns=["Clear","Intermediate","Overcast"]
    fig=occurrence_figure(table,"","Hours")
    return display(fig,locale,"distribution_title",values={"quantity":quantity(column,locale)}),sky_figure_interpretation(df,fig,"sky_conditions",column=column,locale=locale)

def joint_analysis(df,limit=3000.,locale="en"):
    table=sky_light_table(df,threshold_lux=limit);fig=go.Figure()
    for name in ("Clear 0–2 tenths","Intermediate >2–<8","Overcast 8–10 tenths"):
        fig.add_bar(x=table.index,y=table[name],name=name,marker_color=semantic_color_from_text(name))
    axis=f"Hours with horizontal illuminance ≥{limit:,.0f} lux"
    fig.update_layout(template="plotly_white",barmode="stack",title="Exterior light availability by observed sky condition",xaxis_title="Month",yaxis_title=axis,legend=dict(orientation="h",y=-.22))
    return display(fig,locale,"joint_title",extra_labels={axis:msg("joint_axis",locale,threshold=threshold(limit,locale))}),sky_figure_interpretation(df,fig,"sky_joint",args=(limit,),locale=locale)

def scatter_analysis(df,locale="en"):
    from .charts import scatter_chart
    fig=scatter_chart(df,TOTAL,"global_horizontal_radiation_wh_m2","month_index","Sky cover vs global horizontal radiation","Total sky cover [tenths]","GHI [Wh/m²]")
    return display(fig,locale,"scatter_title"),sky_figure_interpretation(df,fig,"sky_scatter",locale=locale)

def threshold_analysis(df,mode,period,locale="en"):
    from .aggregations import threshold_count_by_period,native_interval_hours
    from .charts import threshold_bar_chart
    from .sky_findings import _numeric
    from .i18n.scientific import hours,number
    col=GLOBAL if mode=="Illuminance > 10000 lux" else TOTAL
    # Keep the existing condition operators and source chart calculation.
    values=_numeric(df,col)
    condition=values.gt(10000) if col==GLOBAL else values.le(2) if mode=="Clear sky cover <= 2" else values.ge(8)
    counts=threshold_count_by_period(df,condition,period,label="hours")
    fig=threshold_bar_chart(counts,mode)
    valid=values.notna()
    note=msg("threshold_note",locale,condition=label(mode,locale),duration=hours((condition&valid).sum()*native_interval_hours(df),locale),share=number(100*(condition&valid).sum()/valid.sum(),locale)) if valid.any() else msg("empty",locale)
    key={"Clear sky cover <= 2":"clear_threshold","Overcast sky cover >= 8":"overcast_threshold","Illuminance > 10000 lux":"lux_threshold"}[mode]
    return display(fig,locale,key),note
