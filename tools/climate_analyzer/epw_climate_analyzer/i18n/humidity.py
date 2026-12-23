"""Humidity-specific physical context and explicit navigation labels."""
from .translator import tr
ANALYSES={
    "Climate-conditioned strategy fields":"humidity.analysis.strategy_fields",
    "Humidity variable explorer":"humidity.analysis.explorer",
    "Bioclimatic zones and strategies":"humidity.analysis.bioclimatic",
    "Psychrometric chart":"humidity.analysis.chart",
    "Moisture thresholds":"humidity.analysis.threshold",
    "Psychrometric scatter relationships":"humidity.analysis.scatter",
    "Condensation potential":"humidity.analysis.condensation",
    "Humidity persistence":"humidity.analysis.persistence",
    "Surface moisture sensitivity":"humidity.analysis.surface",
}

def analysis_label(value,locale):
    return tr(ANALYSES[value],locale=locale)

def physical_context(df,column,locale):
    from ..humidity_findings import RH,W,H,SV,RHO,P,numeric,_coincident
    from ..interpretations import _duration_hours_from_count
    from .scientific import hours
    v=numeric(df,column).dropna()
    if v.empty:return ""
    def msg(key,**values):return tr("finding.humidity."+key,locale=locale,**values)
    def duration(mask):return hours(_duration_hours_from_count(df,int(mask.sum())),locale)
    if column==RH:
        both=_coincident(df,RH,W)
        return msg("rh_joint",hours=duration((both[RH]>=80.)&(both[W]<9.))) if not both.empty else msg("rh")
    if column==W:return msg("w",hours=duration(v>10.))
    if column==H:return msg("h",hours=duration(v>55.))
    if column==SV:return msg("sv")
    if column==RHO:return msg("rho")
    if column==P:return msg("p")
    return ""


PSYCH_OPTIONS={
    "Points":"psych.points","Distribution grid":"psych.grid","Climate contour":"psych.contour",
    "Density gradient":"psych.gradient","Sparse points":"psych.sparse","Solid fill":"psych.solid","Contour only":"psych.outline",
    "All years combined":"psych.all_years","Single year":"psych.single_year","Compare selected years":"psych.compare_years",
    "Vapour pressure":"psych.vapour","Enthalpy":"quantity.enthalpy","Frequency":"psych.frequency",
}
def psych_option(value,locale):
    from .explorer import option_label
    return tr(PSYCH_OPTIONS[value],locale=locale) if value in PSYCH_OPTIONS else option_label(value,locale)

def psych_display(fig,locale,axes,representation):
    if locale=="en":return fig
    from .temperature_specific import mark_specific
    from .explorer import calendar_label
    labels={k:tr(v,locale=locale) for k,v in {
        "Dry-bulb temperature [°C]":"psych.axis_t",
        "Moisture content d [g/kg dry air]":"psych.axis_d",
        "Enthalpy i [kJ/kg dry air]":"psych.axis_i",
        "Climate data":"psych.climate_data","Distribution":"psych.distribution",
        "Month":"explorer.month","Year":"explorer.year","Zones":"psych.zones",
        "Frequency [h]":"psych.frequency_h",
    }.items()}
    names={str(t.name):calendar_label(str(t.name),locale) for t in fig.data if t.name}
    for name in names:
        if name in labels:names[name]=labels[name]
    # Zone identifiers and legend groups are canonical; only display names and hover change.
    for t in fig.data:
        group=str(t.legendgroup or "")
        if group.startswith("givoni_zone_"):
            zone_id=int(group.removeprefix("givoni_zone_"))
            shown=zone_name(zone_id,locale)
            names[str(t.name)]=shown if t.showlegend else shown+" · "+tr("explorer.value",locale=locale)
            t.hovertemplate=shown+("<br>"+tr(f"psych.strategy.z{zone_id}",locale=locale) if t.showlegend else "")+"<extra></extra>"
    return mark_specific(fig,locale=locale,title_key="psych.title",
        title_values={"axes":axes,"representation":psych_option(representation,locale)},
        names=names,labels=labels)

def psych_finding(paired,high_w,high_h,caption,locale,*,show_overlay=True):
    from .scientific import hours,number
    from .formatting import format_number
    from ..humidity_findings import W
    axes=tr("finding.psych.axes_id" if "i-d" in caption else "finding.psych.axes_td",locale=locale)
    view="contour" if "climate zone" in caption or "contour" in caption else "grid" if "distribution grid" in caption else "points"
    return " ".join((tr("finding.psych.summary",locale=locale,axes=axes,
        count=format_number(len(paired),locale=locale,decimals=0,grouping=True),
        low=number(paired[W].min(),locale),high=number(paired[W].max(),locale),
        high_w=hours(high_w,locale),high_h=hours(high_h,locale)),
        tr("finding.psych."+view,locale=locale),tr("finding.psych.overlay",locale=locale) if show_overlay else "")).strip()


HUMIDITY_OPTIONS={
    "Threshold hours":"humidity.threshold.hours","Outdoor moisture load":"humidity.threshold.load",
    "Below dry-air threshold":"humidity.threshold.dry","Above humid-air threshold":"humidity.threshold.humid",
    "Relative humidity above 80%":"humidity.threshold.rh",
    "Monthly exposure hours":"humidity.cond.monthly","Dew-point margin duration":"humidity.cond.duration",
    "Monthly water mass":"humidity.load.monthly","Moisture-load duration":"humidity.load.duration",
    "Scatter":"humidity.relation.scatter","Joint probability density":"humidity.relation.density",
    "At or above threshold":"humidity.persistence.above","At or below threshold":"humidity.persistence.below",
}
def humidity_option(value,locale):
    from .explorer import option_label
    return tr(HUMIDITY_OPTIONS[value],locale=locale) if value in HUMIDITY_OPTIONS else option_label(value,locale)

def quantity_with_unit(value,locale):
    from ..relationship_findings import VARS
    from .scientific import quantity_label
    if locale=="en":return value
    column=VARS.get(value) or VARS.get(value.replace(" [g/kg dry air]"," [g/kg]"))
    if not column:
        from .explorer import label
        return label(value,locale)
    q=quantity_label(column,locale)
    if q==column:return value
    return q+(" ["+value.split("[",1)[1] if "[" in value else "")

def humidity_occurrence(df,fig,column,args,locale):
    import pandas as pd
    from ..extended_visualization import W_OCCURRENCE_EDGES,RH_OCCURRENCE_EDGES
    from ..occurrence_reference import REFERENCES,reference_edges
    from ..aggregations import native_interval_hours
    from .scientific import quantity_label
    from .explorer import class_label,label
    basis=args[0] if args else "Hours"
    stat=args[1] if len(args)>1 else "Mean"
    counts=[]
    for trace in fig.data:
        v=pd.to_numeric(pd.Series(list(trace.y)),errors="coerce").dropna()
        if len(v):counts.append((float(v.mean() if basis=="Percentage" else v.sum()),str(trace.name or "")))
    dominant=class_label(max(counts,key=lambda x:x[0])[1],locale) if counts else tr("finding.extended.unknown_class",locale=locale)
    parts=[tr("finding.extended.occurrence",locale=locale,quantity=quantity_label(column,locale),dominant=dominant)]
    parts.append(tr("finding.extended.occurrence_days",locale=locale,stat=label(stat,locale)) if basis=="Days" else tr("finding.extended.occurrence_pct" if basis=="Percentage" else "finding.extended.occurrence_hours",locale=locale))
    if basis=="Days":parts.append(tr("finding.humidity.daily_"+{"Maximum":"max","Minimum":"min"}.get(stat,"mean"),locale=locale))
    edges=tuple((fig.layout.meta or {}).get("occurrence_edges",()))
    if column=="relative_humidity_pct" and edges==RH_OCCURRENCE_EDGES:parts.append(tr("finding.humidity.rh_classes",locale=locale))
    elif column=="humidity_ratio_g_kg" and edges==W_OCCURRENCE_EDGES:parts.append(tr("finding.humidity.w_classes",locale=locale))
    elif column in REFERENCES:
        fixed=edges==reference_edges(column,basis=basis,daily_stat=stat,interval_hours=native_interval_hours(df))
        parts.append(tr("finding.extended.reference_fixed" if fixed else "finding.extended.reference_selected",locale=locale))
        if fixed and column=="moist_air_enthalpy_kj_kg":parts.append(tr("finding.humidity.h_classes",locale=locale))
    parts.append(physical_context(df,column,locale))
    return " ".join(x for x in parts if x)

def append_title_details(fig, detail):
    """Append physical settings to both source and deferred localized titles."""
    from .temperature_specific import PENDING
    meta=dict(fig.layout.meta or {})
    if PENDING in meta:
        pending=dict(meta[PENDING])
        pending["title"] += detail
        meta[PENDING]=pending
        fig.update_layout(meta=meta)
    else:
        fig.update_layout(title_text=str(fig.layout.title.text or "")+detail)
    return fig


def moisture_display(fig,locale,title_key,**values):
    from .temperature_specific import mark_specific
    labels={k:tr(v,locale=locale) for k,v in {
        "At or below dew point":"humidity.cond.at_dew","Surface minus dew point":"humidity.cond.margin",
        "Humidification":"humidity.load.humidify","Dehumidification":"humidity.load.dehumidify",
        "kg water":"humidity.load.kg","kg water/h":"humidity.load.kgh",
        "hours":"explorer.hours","Hours":"explorer.hours",
    }.items()}
    return mark_specific(fig,locale=locale,title_key=title_key,title_values=values,names=labels,labels=labels)

def persistence_summary(table,locale):
    from .scientific import hours
    if table.empty:return tr("temperature.event.none",locale=locale)
    return tr("humidity.persistence.summary",locale=locale,count=hours(len(table),locale),duration=hours(table.duration.max(),locale))

def persistence_display(fig,table,style,quantity,threshold_value,above,locale,extra):
    import re
    from .temperature_specific import mark_specific
    from .scientific import threshold,number,hours,when
    from ..event_severity import severity_unit
    from .formatting import format_number
    shown=quantity_with_unit(quantity,locale)
    names={quantity:shown,"Qualifying event intervals":tr("temperature.event.intervals",locale=locale),f"Threshold: {threshold_value:g}":tr("temperature.event.trace_threshold",locale=locale,value=threshold(threshold_value,locale)),
           "Number of events":tr("temperature.event.count",locale=locale),"Zero excess":tr("temperature.event.zero",locale=locale),
           "Area = cumulative threshold excess":tr("temperature.event.area",locale=locale)}
    labels={**names,"Duration [hours]":tr("humidity.persistence.duration",locale=locale),"Duration [h]":tr("humidity.persistence.duration",locale=locale)}
    note=persistence_summary(table,locale)+" "+tr("temperature.event.method",locale=locale)+" "+extra
    if style=="Duration and intensity":
        worst=table.loc[table.excess.idxmax()];extreme=table.loc[table.peak.idxmax() if above else table.peak.idxmin()]
        unit=severity_unit(quantity,"hours");match=re.search(r"\[([^]]+)\]",quantity)
        note+=" "+tr("finding.humidity.bubble",locale=locale,unit=unit,severity=format_number(float(worst.excess),locale=locale,decimals=2,grouping=True),
            start=when(worst.start.strftime("%d.%m.%Y at %H:%M"),locale),duration=hours(worst.duration,locale),peak=number(extreme.peak,locale),
            peak_unit=match.group(1) if match else "",peak_start=when(extreme.start.strftime("%d.%m.%Y at %H:%M"),locale))
    keys={"Event timeline":"timeline","Duration and intensity":"intensity","Duration distribution":"distribution"}
    return mark_specific(fig,locale=locale,title_key="temperature.event.title_"+keys[style],names=names,labels=labels),note.strip()


def joint_display(fig,values,labels,monthly,dt,style,bins,locale):
    import numpy as np
    from .temperature_specific import mark_specific
    from .scientific import hours
    from .formatting import format_number
    x,y=[quantity_with_unit(v,locale) for v in labels]
    data=dict(count=hours(len(values),locale),x=x,y=y)
    if not monthly:data["hours"]=hours(len(values)*dt,locale)
    note=tr("finding.humidity.joint_monthly" if monthly else "finding.humidity.joint",locale=locale,**data)
    if len(values)>=3:
        corr=values.x.corr(values.y)
        note+=" "+(tr("finding.humidity.pearson",locale=locale,r=format_number(float(corr),locale=locale,decimals=3)) if np.isfinite(corr) else tr("finding.humidity.pearson_undefined",locale=locale))
    note+=" "+(tr("finding.humidity.joint_density",locale=locale,bins=str(bins)) if style=="density" else tr("finding.humidity.joint_points",locale=locale))
    return mark_specific(fig,locale=locale,title_key="humidity.relation.joint_title" if style=="density" else "humidity.relation.paired_title",labels={labels[0]:x,labels[1]:y}),note


SURFACE_LABELS={
    "Surface temperature [°C]":"humidity.surface.temp",
    "Surface RH threshold [%]":"humidity.surface.rh",
    "Surface moisture-risk":"humidity.surface.result",
    "Hours [h]":"humidity.surface.hours",
    "Share of valid hours [%]":"humidity.surface.share",
    "Change from reference [h]":"humidity.surface.change",
    "Active reference":"humidity.surface.active",
}
def surface_label(value,locale):
    return tr(SURFACE_LABELS[value],locale=locale) if value in SURFACE_LABELS else value

def surface_display(fig,hours,denom,ref,ref_hours,relative,locale,*,percentage=False):
    import numpy as np
    from .temperature_specific import mark_specific
    from .scientific import number,threshold
    labels={k:surface_label(k,locale) for k in SURFACE_LABELS}
    note=tr("finding.humidity.surface_base",locale=locale,denom=number(denom,locale))
    finite=hours[np.isfinite(hours)]
    if finite.size:
        displayed=finite-ref_hours if relative else 100*finite/denom if percentage and denom>0 else finite
        note+=" "+tr("finding.humidity.surface_display_range",locale=locale,low=number(displayed.min(),locale),high=number(displayed.max(),locale),unit="%" if percentage and not relative else "h")
    if np.isfinite(ref_hours) and denom>0:note+=" "+tr("finding.humidity.surface_ref",locale=locale,x=threshold(ref[0],locale),y=threshold(ref[1],locale),hours=number(ref_hours,locale),share=number(100*ref_hours/denom,locale),denom=number(denom,locale))
    note+=" "+tr("finding.humidity.surface_physics",locale=locale)
    if np.isnan(hours).any():note+=" "+tr("finding.humidity.surface_grey",locale=locale)
    if relative:note+=" "+tr("finding.humidity.surface_relative",locale=locale)
    note+=" "+tr("finding.humidity.surface_scope",locale=locale)
    return mark_specific(fig,locale=locale,title_key="humidity.surface.title",names=labels,labels=labels),note


def zone_name(zone_id,locale):
    return f"{zone_id}. "+tr(f"psych.zone.z{zone_id}",locale=locale)

def zone_report_table(table,locale):
    """Display copy; original report data and numeric values are retained."""
    if locale=="en":return table
    result=table.copy()
    ids=result["zone"].str.split(".",n=1).str[0].astype(int)
    result["zone"]=[zone_name(i,locale) for i in ids]
    result["design_response"]=[tr(f"psych.strategy.z{i}",locale=locale) for i in ids]
    return result
