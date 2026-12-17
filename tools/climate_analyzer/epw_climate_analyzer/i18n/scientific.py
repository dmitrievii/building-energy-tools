"""Structured scientific presentation from existing statistical intermediates.

No English prose parsing and no scientific calculation changes.
"""
from .translator import tr
from .formatting import format_number
from .explorer import label, calendar_label, ATMOSPHERIC_COLUMNS, GROUND_TEMPERATURE_DEPTHS

TEMPERATURE_COLUMNS = frozenset(("dry_bulb_temperature_c","dry_bulb_temperature_min_c","dry_bulb_temperature_max_c")) | frozenset(GROUND_TEMPERATURE_DEPTHS)
MOISTURE_TEMPERATURES = frozenset(("dew_point_temperature_c","wet_bulb_temperature_c"))
HUMIDITY_COLUMNS = frozenset(("relative_humidity_pct","humidity_ratio_g_kg","moist_air_enthalpy_kj_kg","specific_volume_m3_kg","moist_air_density_kg_m3","atmospheric_station_pressure_pa"))
NARRATIVE_LOCALE = "ige_i18n_interpretation_locale"


def admitted_locale(df, column, route, locale, fig=None):
    from .wind import WIND_COLUMNS
    from .solar_explorer import SOLAR_COLUMNS
    from .sky import SKY_COLUMNS
    from .precipitation_explorer import PRECIP_COLUMNS
    if locale == "en" or column not in TEMPERATURE_COLUMNS | MOISTURE_TEMPERATURES | HUMIDITY_COLUMNS | WIND_COLUMNS | SOLAR_COLUMNS | SKY_COLUMNS | PRECIP_COLUMNS | ATMOSPHERIC_COLUMNS.keys():
        return "en"
    # Language admission never changes the chart capability or data cadence.
    return locale if route in ("Time series / Profile","Heat map","Duration curve","Histogram",
        "Monthly boxplot","Monthly violin plot","Typical daily profile","Monthly occurrence classes",
        "Ridgeline plot","Amplitude") else "en"


def quantity_label(column, locale):
    if column in GROUND_TEMPERATURE_DEPTHS:
        return tr("quantity.ground_temperature_depth",locale=locale,depth=format_number(float(GROUND_TEMPERATURE_DEPTHS[column]),locale=locale,decimals=2))
    if column in ATMOSPHERIC_COLUMNS:
        return tr(ATMOSPHERIC_COLUMNS[column][2],locale=locale)
    from .precipitation_explorer import COLUMNS as PRECIP_KEYS
    if column in PRECIP_KEYS:return tr(PRECIP_KEYS[column],locale=locale)
    from .solar_explorer import KEYS
    if column in KEYS:return tr(KEYS[column],locale=locale)
    from .sky import COLUMNS
    if column in COLUMNS:return tr(COLUMNS[column],locale=locale)
    key={"dry_bulb_temperature_c":"quantity.dry_bulb",
         "dry_bulb_temperature_min_c":"explorer.ground_min",
         "dry_bulb_temperature_max_c":"explorer.ground_max",
         "dew_point_temperature_c":"quantity.dew_point",
         "wet_bulb_temperature_c":"quantity.wet_bulb",
         "relative_humidity_pct":"quantity.relative_humidity","humidity_ratio_g_kg":"quantity.humidity_ratio",
         "moist_air_enthalpy_kj_kg":"quantity.enthalpy","specific_volume_m3_kg":"quantity.specific_volume",
         "moist_air_density_kg_m3":"quantity.moist_air_density","atmospheric_station_pressure_pa":"quantity.station_pressure",
         "wind_speed_m_s":"quantity.wind_speed","wind_direction_deg":"quantity.wind_direction",
         "wind_gust_speed_m_s":"wind.gust_speed","wind_gust_direction_deg":"wind.gust_direction"}.get(column)
    return tr(key,locale=locale) if key else column


def source_statistics(df,column,locale,*,unit=None):
    """Describe available native records; never reinterpret calendar values as hours.

    Scalar arithmetic statistics are explicitly identified as unweighted source
    statistics. Circular wind directions retain their separate physical contract.
    """
    import numpy as np
    import pandas as pd
    from ..climate_model import aggregation_semantics_for
    from ..p66_catalogue import UNITS
    q=quantity_label(column,locale)
    values=pd.to_numeric(df[column],errors="coerce").replace([np.inf,-np.inf],np.nan).dropna()
    circular=aggregation_semantics_for(column) in ("circular mean","paired max direction")
    if circular:values=values[values.between(0,360)]
    if values.empty:return tr("finding.source.empty",locale=locale,quantity=q)
    count=hours(len(values),locale)
    if circular:return tr("finding.source.monthly_direction",locale=locale,quantity=q,count=count)
    u=unit if unit is not None else (ATMOSPHERIC_COLUMNS[column][1] if column in ATMOSPHERIC_COLUMNS else UNITS.get(column,""))
    note=tr("finding.source.scalar_summary",locale=locale,quantity=q,count=count,mean=number(values.mean(),locale),low=number(values.min(),locale),high=number(values.max(),locale),unit=u)
    if str(df.attrs.get("canonical_native_resolution","")).lower()=="monthly":
        note+=" "+tr("finding.source.monthly_scope",locale=locale)
    return note


def moisture_context(df,column,locale):
    from ..humidity_findings import _coincident,T,WB,DP
    if column==DP:return tr("finding.moisture.dew_context",locale=locale)
    if column==WB:
        paired=_coincident(df,T,WB)
        return tr("finding.moisture.wet_context",locale=locale,depression=number((paired[T]-paired[WB]).median(),locale)) if not paired.empty else tr("finding.moisture.wet_context_only",locale=locale)
    if column in HUMIDITY_COLUMNS:
        from .humidity import physical_context
        return physical_context(df,column,locale)
    return ""


def occurrence_finding(df,fig,column,args,locale,thresholds):
    import pandas as pd
    from ..aggregations import native_interval_hours
    from ..interpretations import _duration_hours_from_count
    from ..occurrence_reference import REFERENCES,reference_edges
    from ..extended_visualization import DEW_POINT_OCCURRENCE_EDGES
    from .explorer import class_label
    basis=args[0] if args else "Hours"
    stat=args[1] if len(args)>1 else "Mean"
    counts=[]
    for trace in fig.data:
        values=pd.to_numeric(pd.Series(list(trace.y)),errors="coerce").dropna()
        if len(values):counts.append((float(values.mean() if basis=="Percentage" else values.sum()),str(trace.name or "")))
    dominant=(max(counts)[1] if column in TEMPERATURE_COLUMNS else max(counts,key=lambda pair:pair[0])[1]) if counts else ""
    parts=[tr("finding.extended.occurrence",locale=locale,quantity=quantity_label(column,locale),
        dominant=class_label(dominant,locale) if dominant else tr("finding.extended.unknown_class",locale=locale))]
    parts.append(tr("finding.extended.occurrence_days",locale=locale,stat=label(stat,locale)) if basis=="Days" else
        tr("finding.extended.occurrence_pct" if basis=="Percentage" else "finding.extended.occurrence_hours",locale=locale))
    edges=tuple((fig.layout.meta or {}).get("occurrence_edges",()))
    if column in REFERENCES:
        fixed=edges==reference_edges(column,basis=basis,daily_stat=stat,interval_hours=native_interval_hours(df))
        parts.append(tr("finding.extended.reference_fixed" if fixed else "finding.extended.reference_selected",locale=locale))
        parts.append(tr("finding.extended.wet_classes" if column=="wet_bulb_temperature_c" else "finding.extended.dry_classes",locale=locale))
    if column=="dew_point_temperature_c":
        if basis=="Days":parts.append(tr("finding.extended.dew_daily_"+{"Maximum":"max","Minimum":"min"}.get(stat,"mean"),locale=locale))
        if edges==DEW_POINT_OCCURRENCE_EDGES:parts.append(tr("finding.extended.dew_classes",locale=locale))
    if column in MOISTURE_TEMPERATURES:parts.append(moisture_context(df,column,locale))
    elif column=="dry_bulb_temperature_c":
        low,high=map(float,thresholds);v=pd.to_numeric(df[column],errors="coerce").dropna()
        parts.append(tr("finding.temperature.exposure",locale=locale,low=threshold(low,locale),high=threshold(high,locale),
            low_hours=hours(_duration_hours_from_count(df,int(v.lt(low).sum())),locale),
            high_hours=hours(_duration_hours_from_count(df,int(v.gt(high).sum())),locale)))
    else:parts.append(tr("finding.temperature.envelope",locale=locale))
    return " ".join(parts)


def message(key, locale, **values):
    return tr(key,locale=locale,**values)


def number(value, locale):
    return format_number(float(value),locale=locale,decimals=1,grouping=True)


def hours(value, locale):
    return format_number(float(value),locale=locale,decimals=0 if float(value).is_integer() else 1,grouping=True)


def threshold(value, locale):
    return f"{float(value):g}".replace(".","," if locale!="en" else ".")


def when(value, locale):
    # Source-calendar formatter already resolved the time coordinate.
    text=calendar_label(str(value),locale)
    if " at " in text:
        text=text.replace(" at ",{"de":" um ","es":" a las ","ru":" в ","en":" at "}[locale])
    return text


def mark_narrative(fig, locale):
    if locale!="en":
        meta=dict(fig.layout.meta or {})
        meta[NARRATIVE_LOCALE]=locale
        fig.update_layout(meta=meta)
    return fig
