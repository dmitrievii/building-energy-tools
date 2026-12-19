"""Canonical reference charts shared by the explorer and both report modes."""
from __future__ import annotations
import numpy as np
import pandas as pd
import plotly.graph_objects as go
from .aggregations import native_interval_hours,period_total_series
from .temporal_filtering import display_period_labels,time_basis,CALENDAR_PROFILE
from .chart_theme import metric_color, NV_COLOR, NIGHT_FLUSHING_COLOR, NV_REJECTION_REASON_COLORS

T="dry_bulb_temperature_c"
G="global_horizontal_radiation_wh_m2"
D="diffuse_horizontal_radiation_wh_m2"
N="direct_normal_radiation_wh_m2"
P="liquid_precipitation_depth_mm"
R="precipitation_duration_min"
S="sunshine_duration_s"
SNOW="snow_depth_cm"
TOTAL_FIELDS={G:("Global horizontal irradiation","kWh/m²",.001),
 D:("Diffuse horizontal irradiation","kWh/m²",.001),
 N:("Direct normal irradiation","kWh/m²",.001),
 P:("Liquid precipitation","mm",1.),
 R:("Measured precipitation duration","h",1/60),
 S:("Measured sunshine duration","h",1/3600)}
PERIODS=("Monthly","Weekly","Daily","Seasonal","Annual")

def _numeric(df,c):
    return pd.to_numeric(df.get(c,pd.Series(np.nan,index=df.index)),errors="coerce").replace([np.inf,-np.inf],np.nan)

def _period(df,v,aggregation):
    x=period_total_series(v,df,aggregation)
    x.index=display_period_labels(x.index,aggregation,time_basis(df))
    return x

def _bar(x,title,unit,name,color):
    fig=go.Figure(go.Bar(x=x.index,y=x,name=name,marker_color=color))
    return fig.update_layout(template="plotly_white",title=title,xaxis_title="Period",yaxis_title=unit)

def extensive_total_figure(df,column,aggregation,*,locale="en"):
    label,unit,factor=TOTAL_FIELDS[column]
    v=_numeric(df,column);v=v.where(v.ge(0))
    if column in (R,S):
        # Source-duration records have a physical upper bound.
        v=v.where(v.le(native_interval_hours(df)*(60 if column==R else 3600)+1e-6))
    x=_period(df,v*factor,aggregation)
    x=x.dropna()
    if x.empty:raise ValueError("No valid observations for this accumulation.")
    f=_bar(x,f"{label} · {aggregation.lower()} total",unit,label,metric_color(column))
    from .aggregations import population_provenance
    f.update_layout(meta={"observation_population":population_provenance(len(df),int(v.notna().sum()))})
    from .calendar_heatmap_axes import set_period_axis_scope,apply_monthly_axes
    set_period_axis_scope(f,df,aggregation=aggregation);apply_monthly_axes(f)
    if column in (G,D,N):
        from .i18n.solar_final import total_display
        return total_display(f,df,column,aggregation,locale)
    if column==S and locale!="en":
        from .i18n.sky import total_sunshine_display
        return total_sunshine_display(f,df,aggregation,locale)
    if column in (P,R) and locale!="en":
        from .i18n.precipitation import total_display
        return total_display(f,df,column,aggregation,x,locale)
    peak=x.idxmax();low=x.idxmin()
    basis="Each calendar-profile bar is the mean of equivalent per-year period totals." if time_basis(df)==CALENDAR_PROFILE else "Each bar sums valid observed intervals within its period."
    note=(f"{label}: the plotted {aggregation.lower()} total ranges from {x.min():,.2f} {unit} "
          f"({low}) to {x.max():,.2f} {unit} ({peak}). {basis} ")
    if column in (G,D,N):
        note+=("Irradiation refers to the horizontal plane." if column!=N else "Direct normal irradiation refers to a plane perpendicular to the solar beam.")
        note+=" The period totals describe the incident solar resource for architectural exposure and solar-energy studies."
    elif column==P:
        from .precipitation_findings import rainfall_summary
        note+=rainfall_summary(df)
    elif column==R:
        from .precipitation_findings import measured_duration_summary
        note+=measured_duration_summary(df)
    else:
        from .sky_findings import sunshine_interpretation
        note+=sunshine_interpretation(df)
    return f,note

def snow_hours_figure(df,aggregation="Monthly",*,locale="en"):
    from .precipitation_findings import snow_summary
    v=_numeric(df,SNOW);v=v.where(v.ge(0))
    x=_period(df,v.gt(0).astype(float).where(v.notna())*native_interval_hours(df),aggregation)
    if x.empty or not x.notna().any():raise ValueError("No valid snow-depth observations.")
    f=_bar(x,"Snow-cover duration","Observed snow-cover hours","Snow cover",metric_color(SNOW))
    from .calendar_heatmap_axes import set_period_axis_scope,apply_monthly_axes
    set_period_axis_scope(f,df,aggregation=aggregation);apply_monthly_axes(f)
    if locale!="en":
        from .i18n.precipitation import snow_hours_display
        return snow_hours_display(f,df,x,locale)
    return (f,snow_summary(df)+f" Native snow observations use {native_interval_hours(df)*60:g}-minute intervals.")

def temperature_threshold_figure(df,aggregation,*,low=18.,high=26.,mode="Heating and cooling thresholds",locale="en"):
    from .chart_theme import HEATING_COLOR,COOLING_COLOR
    v=_numeric(df,T);dt=native_interval_hours(df)
    from .i18n import tr
    if low>high:raise ValueError(tr("temperature.threshold.invalid",locale=locale))
    from .aggregations import observation_probability, population_provenance
    eligible=v.notna()
    scope=pd.Series(True,index=df.index)
    pairs=[(f"Below {low:g} °C",v.lt(low),HEATING_COLOR),(f"Above {high:g} °C",v.gt(high),COOLING_COLOR)]
    if mode=="Below heating threshold":pairs=pairs[:1]
    elif mode=="Above cooling threshold":pairs=pairs[1:]
    elif mode=="Frost hours (Tdry < 0 °C)":pairs=[("Below 0 °C",v.lt(0),HEATING_COLOR)]
    elif mode!="Heating and cooling thresholds":
        night=(df.index.hour>=20)|(df.index.hour<=6)
        scope=pd.Series(night,index=df.index)
        eligible=eligible & night
        pairs=[("Above 20 °C · 20:00–06:59",v.gt(20)&night,COOLING_COLOR)]
    f=go.Figure();parts=[];localized_parts=[];localized_names={}
    for label,mask,color in pairs:
        x=_period(df,mask.astype(float).where(eligible)*dt,aggregation)
        if x.empty:raise ValueError(tr("temperature.threshold.empty",locale=locale))
        f.add_bar(x=x.index,y=x,name=label,marker_color=color)
        stats=observation_probability(mask.astype("boolean").where(v.notna()),eligible=scope)
        amount=float(stats["exceeding"]*dt)
        parts.append(f"{label}: {amount:,.1f} h")
        if locale!="en":
            from .i18n.temperature_specific import threshold_trace_label
            from .i18n.formatting import format_number
            localized_names[label]=threshold_trace_label(label,locale)
            localized_parts.append(f"{localized_names[label]}: {format_number(amount,locale=locale,grouping=True)} h")
    f.update_layout(meta={"observation_population":population_provenance(int(scope.sum()),int(eligible.sum()))})
    criteria="; ".join(label for label,_,_ in pairs)
    f.update_layout(template="plotly_white",title=f"Temperature threshold hours · {criteria} ({aggregation})",xaxis_title="Season" if aggregation=="Seasonal" else "Period",yaxis_title="Hours",barmode="group",legend=dict(orientation="h",y=-.23))
    from .calendar_heatmap_axes import set_period_axis_scope,apply_monthly_axes
    set_period_axis_scope(f,df,aggregation=aggregation);apply_monthly_axes(f)
    if locale!="en":
        from .i18n.temperature_specific import mark_specific
        mark_specific(f,locale=locale,title_key="temperature.threshold.title_criterion",title_values={"criterion":"; ".join(localized_names.values()),"aggregation":tr("period."+aggregation.lower(),locale=locale)},names=localized_names)
        return f,tr("finding.temperature.threshold_summary",locale=locale,parts="; ".join(localized_parts),hours=format_number(float(eligible.sum()*dt),locale=locale,grouping=True),aggregation=tr("period."+aggregation.lower(),locale=locale))
    return f,("The selected outdoor-temperature thresholds identify "+ "; ".join(parts)+
        f" across {float(eligible.sum()*dt):,.1f} valid eligible hours. Bars describe their {aggregation.lower()} timing and support seasonal heating, cooling and envelope-exposure assessment.")

def eligibility_figure(df,name,period,*,view="total",reference_df=None,ledger=None,t_min=16.,t_max=26.,w_max=9.,hot=26.,cool=20.,locale="en"):
    from .p6_dashboard import design_ledgers
    from .charts import temporal_heatmap_chart
    from .passive_design_findings import night_flushing_interpretation
    col={"nv":"Natural ventilation","night":"Night flushing","shade":"Solar protection screening"}[name]
    if ledger is None:ledger=design_ledgers(df,reference_df=reference_df,t_min=t_min,t_max=t_max,w_max=w_max,hot=hot,cool=cool)[0]
    if col not in ledger or not ledger[col].notna().any():raise ValueError("No valid candidate hours.")
    v=ledger[col];dt=native_interval_hours(df);valid=float(v.notna().sum()*dt);eligible=float(v.sum())
    if view=="total":
        x=_period(df,v,period)
        f=_bar(x,col+" · "+period.lower(),"Hours",col,{"nv":NV_COLOR,"night":NIGHT_FLUSHING_COLOR,"shade":"#D69A24"}[name])
    elif view=="map":
        column={"nv":"natural_ventilation_suitable","night":"night_flushing_suitable","shade":"screen"}[name]
        data=pd.DataFrame({column:v/dt},index=df.index);data.attrs.update(df.attrs)
        f=temporal_heatmap_chart(data,column,period.lower(),"Hour of day","Mean",col+" · eligibility","0/1")
    else:raise ValueError("Unknown screening view.")
    if name=="shade":
        from .i18n.solar_final import protection_display
        return protection_display(f,df,v,locale,period,view)
    note=f"{col}: {eligible:,.1f} of {valid:,.1f} valid candidate hours ({eligible/valid*100:.1f}%) satisfy the configured criterion. "
    if name=="nv":note+=f"Outdoor air is within {t_min:g}–{t_max:g} °C and humidity ratio is 0–{w_max:g} g/kg. The distribution identifies opportunities for outdoor-air ventilation."
    elif name=="night":note+=night_flushing_interpretation(df,v.gt(0),hot_day_c=hot,night_max_c=cool)
    else:note+="Outdoor air reaches 24 °C and coincident mean horizontal irradiance reaches 250 W/m². These hours guide the timing of external solar protection."
    if view=="map":
        note+=" Cell values represent the fraction of valid candidate observations satisfying the screen."
        # Identify recurring clock-hour opportunity from the same valid ledger.
        by_hour=v.groupby(df.index.hour).agg(["sum","count"])
        shares=100.*by_hour["sum"].div(by_hour["count"].replace(0,np.nan)*dt).dropna()
        if not shares.empty:
            if shares.max()>0:
                peak=int(shares.idxmax())
                note+=f" The highest observed clock-hour suitability occurs at {peak:02d}:00 ({shares.max():.1f}% of valid intervals at that hour)."
            else:note+=" All observed clock hours have zero qualifying duration."
    else:
        observed=x.dropna()
        if not observed.empty:
            peak=observed.idxmax();low=observed.idxmin()
            note+=f" The plotted {period.lower()} eligible duration ranges from {observed.min():,.1f} h ({low}) to {observed.max():,.1f} h ({peak})."
            if time_basis(df)==CALENDAR_PROFILE:
                note+=" Equivalent calendar periods show mean per-year totals."
        note+=" This temporal distribution informs seasonal and daily opening schedules."
    if locale!="en" and name in ("nv","night"):
        from .i18n.nv import reference_display
        return reference_display(f,df,v,locale,name=name,period=period,view=view,t_min=t_min,t_max=t_max,w_max=w_max,hot=hot,cool=cool)
    return f,note

def passive_matrix_figure(df, *, locale="en"):
    from .decisions import _passive_strategy_masks,passive_strategy_monthly_ledger,passive_strategy_table
    from .passive_design_findings import monthly_strategy_matrix
    from .temporal_filtering import display_period_labels,time_basis
    from .i18n.passive import presentation,note
    masks=_passive_strategy_masks(df)
    ledger=passive_strategy_monthly_ledger(df,masks=masks)
    table=ledger["hours"].copy()
    if table.empty:raise ValueError("No supported passive strategies.")
    table.index=display_period_labels(table.index,"Monthly",time_basis(df))
    fig=monthly_strategy_matrix(table,"Monthly passive and HVAC strategy screens",ledger=ledger)
    return presentation(fig,locale,monthly=True),note(df,passive_strategy_table(df,masks=masks),locale,monthly=True)


def passive_annual_result(df, *, by_year=False, locale="en"):
    from .decisions import passive_strategy_annual
    from .passive_design_findings import passive_annual_figure
    from .i18n.passive import presentation,note
    table=passive_strategy_annual(df,by_year=by_year)
    fig=passive_annual_figure(table,by_year=by_year)
    return presentation(fig,locale,by_year=by_year),note(df,table,locale,by_year=by_year),table


def nv_special_figure(df,style,*,mask=None,t_min=16.,t_max=26.,w_max=9.,wind_min=None,wind_max=None,locale="en"):
    """Reference NV views with the same admitted mask and physical-hour accounting."""
    from .decisions import natural_ventilation_condition,rejection_reasons_for_nv
    from .p3_comfort import eligibility_mask,persistence,persistence_monthly
    from .p3_ui import nv_sensitivity_figure,persistence_interpretation
    from .p3_persistence_chart import persistence_figure
    from .directional_climate import (directional_table,directional_figure,directional_interpretation,
        directional_class_table,directional_class_figure,class_interpretation)
    if mask is None:
        mask=natural_ventilation_condition(df,t_min_c=t_min,t_max_c=t_max,d_max_g_kg=w_max,
                                         wind_min_m_s=wind_min,wind_max_m_s=wind_max)
    mask=eligibility_mask(df,mask,wind=wind_min is not None or wind_max is not None)
    dt=native_interval_hours(df)
    if style=="Persistence":
        table=persistence(df,mask);counts=persistence_monthly(table,2.)
        if counts.empty or not counts["Observed days"].notna().any():raise ValueError("No observed days with known suitability.")
        fig=persistence_figure(counts,"Day availability · at least 2 uninterrupted hours")
        if locale!="en":
            from .i18n.nv import persistence_display
            return persistence_display(fig,counts,2.,False,locale)
        return fig,persistence_interpretation(2.,counts=counts)
    if style=="Daily duration":
        table=persistence(df,mask);v=table["Suitable hours [h]"].dropna().sort_values(ascending=False)
        if v.empty:raise ValueError("No observed days with known suitability.")
        f=go.Figure(go.Scatter(x=np.arange(1,len(v)+1),y=v,mode="lines",name="Suitable hours",line=dict(color=NV_COLOR)))
        f.update_layout(template="plotly_white",title="Daily natural-ventilation suitable-hours duration curve",
                        xaxis_title="Ranked observed days",yaxis_title="Suitable hours/day")
        return f,(f"Across {len(v):,} days with known screening observations, daily suitable duration ranges from "
                  f"{v.min():.1f} to {v.max():.1f} h. The ranked curve shows how frequently days offer extended outdoor-air ventilation opportunities; partial days contribute their observed hours.")
    if style=="Temperature–wind suitability":
        return nv_sensitivity_figure(df,mask,temperature_limits=(t_min,t_max),
            wind_limits=(wind_min,wind_max) if wind_min is not None and wind_max is not None else None)
    if style=="Rejected reasons":
        reasons=rejection_reasons_for_nv(df,t_min,t_max,w_max,wind_min_m_s=wind_min,wind_max_m_s=wind_max)
        f=go.Figure(go.Bar(x=reasons["reason"],y=reasons["hours"],marker_color=[NV_REJECTION_REASON_COLORS[reason] for reason in reasons["reason"]]))
        f.update_layout(template="plotly_white",title="Natural-ventilation rejected reasons",xaxis_title="Reason",yaxis_title="Hours")
        peak=reasons.iloc[0]
        return f,(f"The largest rejection duration is {peak['reason'].lower()} ({peak['hours']:,.1f} h). "
                  "The bars report physical observed hours outside each configured temperature, moisture or wind limit. Reasons can coincide within one interval.")
    if style=="Directional suitability":
        table=directional_table(df,radial="Eligible hours",colour="Natural ventilation suitability",nv_mask=mask)
        fig=directional_figure(table,"Eligible hours","Natural ventilation suitability","Directionally classified strict-screen eligible hours")
        from .i18n.nv import directional_display
        from .i18n.wind import rose_period
        return directional_display(fig,table,locale,radial="Eligible hours",quantity="Natural ventilation suitability",view="Strict-screen eligible hours",period=rose_period("Annual",None,locale),classes=False)
    if style=="Wind during suitable hours":
        view=df.loc[mask.eq(1)].copy();view.attrs.update(df.attrs)
        if view.empty:raise ValueError("No suitable ventilation hours.")
        table=directional_class_table(view,quantity="Wind speed",radial="Hours",nv_mask=mask)
        if table.attrs["valid_hours"]<=0:raise ValueError("No valid coincident non-calm observations.")
        fig=directional_class_figure(table,"Mean wind during natural-ventilation-suitable hours")
        from .i18n.nv import directional_display
        from .i18n.wind import rose_period
        return directional_display(fig,table,locale,radial="Hours",quantity="Wind speed",view="Wind during suitable hours",period=rose_period("Annual",None,locale),classes=True)
    raise ValueError("Unknown ventilation chart.")
