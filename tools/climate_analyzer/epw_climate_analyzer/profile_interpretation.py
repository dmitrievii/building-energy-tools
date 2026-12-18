"""One scientific interpretation adapter for all ordinary climate profile routes.

The interactive explorer, generated standard report and comprehensive atlas
call the same statistic-sensitive interpretation function. Route identifiers
and interface wording never change the inferred physical quantity.
"""
from __future__ import annotations

def canonical_profile_kind(kind, title="", args=()):
    """Map chart representations to the same scientific interpretation kind."""
    route=str(kind or "").strip().lower()
    if route not in ("time_series","time series / profile","profile","percentile","native"):
        return route
    if route=="native":return "native"
    description=(str(title or "")+" "+" ".join(map(str,args or ()))).lower()
    if "observed values" in description or "calculated values" in description or "native observations" in description:
        return "time_series"
    if "p05" in description and "p95" in description:
        return "percentile"
    if route=="percentile":return "percentile"
    if route in ("time_series","time series / profile"):return "profile"
    return route

PROFILE_KINDS=frozenset(("native","time_series","time series / profile","profile","percentile"))

# Quantity taxonomy is shared with live chart dispatch. The same quantity
# receives one scientific interpretation regardless of its navigation tab.
MOIST_AIR_QUANTITIES=frozenset((
    "dew_point_temperature_c","wet_bulb_temperature_c",
    "relative_humidity_pct","humidity_ratio_g_kg",
    "moist_air_enthalpy_kj_kg","specific_volume_m3_kg",
    "moist_air_density_kg_m3","atmospheric_station_pressure_pa",
))


def profile_interpretation(
    df,fig,kind,*,domain,column,title="",args=(),thresholds=(18.,26.),
    latitude=None,plane="reference vertical south-facing plane",locale="en",
):
    """Interpret an actual profile figure consistently in all delivery formats.

    All time/percentile conclusions refer to the provided plotted figure and
    its source weather observations. Chart construction is unchanged.
    """
    route=str(kind or "").lower()
    if route not in PROFILE_KINDS:
        raise ValueError("A statistical climate profile is required.")
    actual_title=str(title or getattr(getattr(getattr(fig,"layout",None),"title",None),"text","") or "")
    canonical=canonical_profile_kind(kind,actual_title,args)
    name=quantity_domain(column,domain).lower()
    if locale!="en":
        from .i18n.explorer import ATMOSPHERIC_COLUMNS
        if column in ATMOSPHERIC_COLUMNS:
            from .i18n.sky import finding
            return finding(df,fig,canonical,column,locale,title=actual_title,args=args)
    if locale!="en":
        from .i18n.precipitation_explorer import PRECIP_COLUMNS,finding
        if column in PRECIP_COLUMNS:return finding(df,fig,canonical,column,locale,title=actual_title,args=args)
    if locale!="en" and name.startswith("solar"):
        from .i18n.solar_explorer import SOLAR_COLUMNS,finding
        if column in SOLAR_COLUMNS:return finding(df,fig,canonical,column,locale,title=actual_title,args=args)
    if locale!="en" and name.startswith(("sky","illuminance")):
        from .i18n.sky import SKY_COLUMNS,finding
        if column in SKY_COLUMNS:return finding(df,fig,canonical,column,locale,title=actual_title,args=args)
    if locale!="en" and name.startswith("wind"):
        from .i18n.wind import wind_explorer_finding
        return wind_explorer_finding(df,fig,canonical,column,locale,args=args)
    if str(df.attrs.get("canonical_native_resolution","")).lower()=="monthly":
        from .p66_catalogue import LABELS,UNITS
        from .climate_model import aggregation_semantics_for
        import pandas as pd
        label=LABELS.get(column,column.replace("_"," ")).lower()
        unit=UNITS.get(column,"")
        values=pd.to_numeric(df[column],errors="coerce").dropna()
        from .i18n.scientific import TEMPERATURE_COLUMNS,MOISTURE_TEMPERATURES,HUMIDITY_COLUMNS,quantity_label,number
        localized=locale!="en" and column in (TEMPERATURE_COLUMNS | MOISTURE_TEMPERATURES | HUMIDITY_COLUMNS)
        if localized:
            from .i18n import tr
            from .i18n.explorer import calendar_label
            quantity=quantity_label(column,locale)
            if values.empty:return tr("finding.temperature.monthly_empty",locale=locale,quantity=quantity)
            return tr("finding.temperature.monthly_native",locale=locale,quantity=quantity,count=str(len(values)),low=number(values.min(),locale),high=number(values.max(),locale),unit=unit,low_at=calendar_label(pd.Timestamp(values.idxmin()).strftime("%b %Y"),locale),high_at=calendar_label(pd.Timestamp(values.idxmax()).strftime("%b %Y"),locale))
        if values.empty:return f"No valid native monthly {label} observations."
        count=f"{len(values):,} valid native monthly {label} observations"
        if aggregation_semantics_for(column) in ("circular mean","paired max direction"):
            return (count+". Compass bearings describe meteorological FROM directions; "
                    "the monthly sequence identifies seasonal directional changes.")
        lo,hi=values.idxmin(),values.idxmax()
        when=lambda t: pd.Timestamp(t).strftime("%b %Y")
        method=("Monthly totals quantify the observed seasonal accumulation."
                if aggregation_semantics_for(column)=="sum" else
                "Monthly values describe the observed seasonal variation.")
        return (f"{count}: lowest {values.min():,.1f} {unit} in {when(lo)}, "
                f"highest {values.max():,.1f} {unit} in {when(hi)}. "+method)
    # Dispatch by physical quantity BEFORE page domain. Dew point and wet bulb
    # also appear in Temperature explorer, while the same graph is catalogued
    # under Humidity and Psychrometrics in Atlas/report. Domain-first dispatch
    # previously produced two different interpretations for identical figures.
    if column in MOIST_AIR_QUANTITIES:
        from .humidity_findings import humidity_figure_interpretation
        return humidity_figure_interpretation(
            df,fig,canonical,column=column,title=actual_title,args=args,locale=locale)
    if name.startswith("temperature"):
        from .temperature_findings import temperature_figure_interpretation
        return temperature_figure_interpretation(
            df,fig,canonical,column=column,title=actual_title,thresholds=thresholds,locale=locale)
    if name.startswith("humidity"):
        from .humidity_findings import humidity_figure_interpretation
        return humidity_figure_interpretation(
            df,fig,canonical,column=column,title=actual_title,args=args)
    if name.startswith("wind"):
        from .wind_findings import wind_figure_interpretation
        return wind_figure_interpretation(
            df,fig,canonical,column=column,title=actual_title,args=args)
    if name.startswith("solar"):
        from .solar_findings import solar_figure_interpretation
        return solar_figure_interpretation(
            df,fig,canonical,column=column,title=actual_title,args=args,plane=plane)
    if name.startswith("sky") or name.startswith("illuminance"):
        from .sky_findings import sky_figure_interpretation
        return sky_figure_interpretation(
            df,fig,canonical,column=column,title=actual_title,args=args,latitude=latitude)
    if name.startswith("precipitation") or name.startswith("snow"):
        from .precipitation_findings import precipitation_figure_interpretation
        return precipitation_figure_interpretation(
            df,fig,canonical,column=column,title=actual_title,args=args)
    # Generic explorers (e.g. Atmospheric context) route by the selected
    # physical quantity rather than the page heading. Keep all existing chart
    # pages functional when they use the same generic explorer component.
    if column in MOIST_AIR_QUANTITIES:
        from .humidity_findings import humidity_figure_interpretation
        return humidity_figure_interpretation(
            df,fig,canonical,column=column,title=actual_title,args=args)
    if "temperature" in column:
        from .temperature_findings import temperature_figure_interpretation
        return temperature_figure_interpretation(
            df,fig,canonical,column=column,title=actual_title,thresholds=thresholds)
    from .interpretations import variable_interpretation
    return variable_interpretation(
        df,column,actual_title or column,"")


def profile_band(fig,kind="",title=""):
    """Identify the statistical envelope from the traces actually rendered.

    A standard-report title need not contain 'min–mean–max', while the plotted
    Minimum and Maximum traces have exactly the same meaning as on the website.
    """
    names=[str(getattr(t,"name","") or "").lower() for t in getattr(fig,"data",())]
    p05=any("p05" in n for n in names)
    p95=any("p95" in n for n in names)
    if p05 and p95:return "percentile"
    minimum=any(n in ("min","minimum") for n in names)
    maximum=any(n in ("max","maximum") for n in names)
    if minimum and maximum:return "minmax"
    if len(names)==1 and names[0] in ("mean","median","observed values"):
        return ""
    label=str(title or "").lower()
    if "p05" in label and "p95" in label:return "percentile"
    if ("min–mean–max" in label or "min-mean-max" in label):return "minmax"
    return "percentile" if kind=="percentile" else ""


def profile_centre(fig,kind="",title=""):
    """Select the central statistic represented by a figure's actual traces."""
    names=[str(getattr(t,"name","") or "").lower() for t in getattr(fig,"data",())]
    if any(n in ("total","sum") for n in names):return "total"
    if any(n=="circular mean" for n in names):return "circular mean"
    if any(n=="median" for n in names):return "median"
    if any(n=="mean" for n in names):return "mean"
    if profile_band(fig,kind,title)=="percentile":return "median"
    label=str(title or "").lower()
    return "median" if "median" in label or kind=="percentile" else "mean"


# R2.8: one entrypoint for all ordinary variable representations.
GENERIC_KINDS=frozenset(("native","time_series","time series / profile","profile",
    "percentile","heatmap","duration","histogram","box","violin","diurnal",
    "occurrence","amplitude"))
_KIND_ALIASES={"heat map":"heatmap","duration curve":"duration",
    "monthly boxplot":"box","monthly violin plot":"violin",
    "typical daily profile":"diurnal","monthly occurrence classes":"occurrence"}


def quantity_domain(column,domain=""):
    """Use the physical registry, with a domain fallback for uncatalogued fields."""
    if column in MOIST_AIR_QUANTITIES:return "Humidity and Psychrometrics"
    # Imported lazily because the atlas registry also imports the report module.
    from .p66_catalogue import VARIABLE_GROUPS
    for family,variables in VARIABLE_GROUPS.items():
        if any(c==column for c,_,_ in variables):return family
    if "temperature" in str(column):return "Temperature"
    return str(domain or "")


def generic_figure_interpretation(df,fig,kind,*,domain,column,title="",args=(),
                                  thresholds=(18.,26.),latitude=None,plane=None,locale="en"):
    """Shared website/standard/atlas interpreter for a variable representation.

    The caller supplies the actual plotted scope (wet-only and selected months
    included) and semantic chart arguments, never navigation-specific prose.
    """
    route=str(kind).strip().lower()
    route=_KIND_ALIASES.get(route,route)
    if route not in GENERIC_KINDS:
        raise ValueError("Unsupported generic variable representation: "+route)
    family=quantity_domain(column,domain)
    if locale!="en" and str(df.attrs.get("canonical_native_resolution","")).lower()=="monthly" and route not in PROFILE_KINDS:
        from .i18n.scientific import source_statistics
        return source_statistics(df,column,locale)
    if locale!="en":
        from .i18n.explorer import ATMOSPHERIC_COLUMNS
        if column in ATMOSPHERIC_COLUMNS:
            from .i18n.sky import finding
            return finding(df,fig,route,column,locale,title=title or str(fig.layout.title.text or ""),args=args)
    if locale!="en":
        from .i18n.precipitation_explorer import PRECIP_COLUMNS,finding
        if column in PRECIP_COLUMNS:return finding(df,fig,route,column,locale,title=title,args=args)
    if locale!="en" and family.startswith("Solar"):
        from .i18n.solar_explorer import SOLAR_COLUMNS,finding
        if column in SOLAR_COLUMNS:return finding(df,fig,route,column,locale,title=title,args=args)
    if locale!="en" and family.startswith(("Sky","Illuminance")):
        from .i18n.sky import SKY_COLUMNS,finding
        if column in SKY_COLUMNS:
            actual_title=str(title or getattr(fig.layout.title,"text","") or "")
            return finding(df,fig,route,column,locale,title=actual_title,args=args)
    if locale!="en" and family.startswith("Wind"):
        from .i18n.wind import wind_explorer_finding
        note=wind_explorer_finding(df,fig,route,column,locale,args=args)
        if route=="heatmap" and len(args)>=3:
            from .aggregations import heatmap_has_single_observation_cells
            from .i18n import tr
            from .i18n.explorer import label
            note+=" "+(tr("finding.profile.single_cell",locale=locale) if heatmap_has_single_observation_cells(df,args[0],args[1]) else tr("finding.profile.cell_stat",locale=locale,stat=label(args[2],locale),comparison=label(args[1],locale)))
        return note
    plane=plane or df.attrs.get("r24_solar_plane","reference vertical south-facing plane")
    actual_title=str(title or getattr(getattr(fig.layout,"title",None),"text","") or "")
    args=tuple(args or ())
    if route in PROFILE_KINDS:
        return profile_interpretation(df,fig,route,domain=family,column=column,
            title=actual_title,args=args,thresholds=thresholds,latitude=latitude,plane=plane,locale=locale)
    from .p66_catalogue import LABELS,UNITS
    label=LABELS.get(column,column.replace("_"," "))
    # Non-profile titles are presentation labels; construct the same semantic
    # description from controls rather than infer science from a page heading.
    semantic_title=label+" · "+route+" · "+" · ".join(map(str,args))
    if not args:semantic_title=actual_title
    from .i18n.scientific import TEMPERATURE_COLUMNS,MOISTURE_TEMPERATURES,HUMIDITY_COLUMNS
    localized=locale!="en" and column in (TEMPERATURE_COLUMNS | MOISTURE_TEMPERATURES | HUMIDITY_COLUMNS)
    if localized and route=="occurrence" and column in HUMIDITY_COLUMNS:
        from .i18n.humidity import humidity_occurrence
        return humidity_occurrence(df,fig,column,args,locale)
    if localized and route=="occurrence" and column not in HUMIDITY_COLUMNS:
        from .i18n.scientific import occurrence_finding
        return occurrence_finding(df,fig,column,args,locale,thresholds)
    if route=="diurnal":
        # Use the centre curves actually drawn by diurnal_figure. They contain
        # complete clock-hour aggregates (including extensive interval sums).
        import numpy as np
        points=[]
        for trace in fig.data:
            if getattr(trace,"customdata",None) is None:continue
            y=np.asarray(trace.y,dtype=float)
            x=list(trace.x)
            month=str(getattr(trace,"name","") or "")
            points.extend((float(v),month,x[i]) for i,v in enumerate(y)
                          if i<len(x) and np.isfinite(v))
        if points:
            low=min(points,key=lambda p:p[0]);high=max(points,key=lambda p:p[0])
            centre=str(args[1]).lower() if len(args)>1 else "mean"
            unit=UNITS.get(column,str(fig.layout.yaxis.title.text or ""))
            if localized:
                from .i18n import tr
                from .i18n.scientific import quantity_label,number,moisture_context
                from .i18n.explorer import calendar_label,label as local_label
                text=tr("finding.extended.diurnal",locale=locale,quantity=quantity_label(column,locale),metric=local_label(centre.capitalize(),locale),low_month=calendar_label(low[1],locale),high_month=calendar_label(high[1],locale),low_time=f"{int(low[2]):02d}:00",high_time=f"{int(high[2]):02d}:00",low=number(low[0],locale),high=number(high[0],locale),unit=unit)
                return (text+" "+moisture_context(df,column,locale)).strip()
            return (f"The plotted month–hour {centre} of {label.lower()} is lowest in "
                    f"{low[1]} at {int(low[2]):02d}:00 ({low[0]:,.1f} {unit}) and highest in "
                    f"{high[1]} at {int(high[2]):02d}:00 ({high[0]:,.1f} {unit}). "
                    "Each monthly profile groups valid records by hour of day. "
                    + (f"The shaded band shows {args[2]} for each month and hour." if len(args)>2 and args[2]!="None" else "No variability band is displayed.")
                    +(" "+_quantity_physics(df,column) if family.startswith("Humidity") else ""))
        if localized:
            from .i18n import tr
            return tr("finding.extended.no_points",locale=locale)
    if route=="amplitude":
        import numpy as np
        from .period_display import format_plotted_time,english_calendar_date
        values=[]
        for trace in fig.data:
            if getattr(trace,"y",None) is None:continue
            x=list(trace.x)
            values.extend((float(v),x[i]) for i,v in enumerate(np.asarray(trace.y,dtype=float))
                          if i<len(x) and np.isfinite(v))
        if values:
            high=max(values,key=lambda p:p[0])
            period=str(args[0]).lower() if args else "selected-period"
            when=format_plotted_time(high[1],df,title=semantic_title)
            mean=float(np.mean([v for v,_ in values]))
            if localized:
                from .i18n import tr
                from .i18n.scientific import quantity_label,number,moisture_context,when as local_when
                from .i18n.explorer import label as local_label
                text=tr("finding.extended.amplitude",locale=locale,quantity=quantity_label(column,locale),period=local_label(period.capitalize(),locale),mean=number(mean,locale),high=number(high[0],locale),at=local_when(when,locale))
                return (text+" "+moisture_context(df,column,locale)).strip()
            return (f"The mean plotted {period} {label.lower()} amplitude is {mean:,.1f} K; "
                    f"maximum {high[0]:,.1f} K at {english_calendar_date(when)}. "
                    "Amplitude equals the observed within-period maximum minus minimum. "
                    "At least two valid observations define a period range."
                    +(" "+_quantity_physics(df,column) if family.startswith("Humidity") else ""))
        if localized:
            from .i18n import tr
            return tr("finding.extended.no_points",locale=locale)
    if family.startswith("Temperature"):
        from .temperature_findings import temperature_figure_interpretation
        note=temperature_figure_interpretation(df,fig,route,column=column,
            title=semantic_title,thresholds=thresholds,locale=locale)
    elif family.startswith("Humidity"):
        from .humidity_findings import humidity_figure_interpretation
        note=humidity_figure_interpretation(df,fig,route,column=column,title=semantic_title,args=args,locale=locale)
    elif family.startswith("Wind"):
        from .wind_findings import wind_figure_interpretation
        note=wind_figure_interpretation(df,fig,route,column=column,title=semantic_title,args=args)
    elif family.startswith("Solar"):
        from .solar_findings import solar_figure_interpretation
        note=solar_figure_interpretation(df,fig,route,column=column,title=semantic_title,args=args,plane=plane)
    elif family.startswith(("Sky","Illuminance")):
        from .sky_findings import sky_figure_interpretation
        note=sky_figure_interpretation(df,fig,route,column=column,title=semantic_title,args=args,latitude=latitude)
    elif family.startswith(("Precipitation","Snow")):
        from .precipitation_findings import precipitation_figure_interpretation
        note=precipitation_figure_interpretation(df,fig,route,column=column,title=semantic_title,args=args)
    else:
        from .interpretations import variable_interpretation
        note=variable_interpretation(df,column,label.lower(),UNITS.get(column,""))
    if route=="heatmap" and len(args)>=3:
        from .aggregations import heatmap_has_single_observation_cells
        if heatmap_has_single_observation_cells(df,args[0],args[1]):
            if locale!="en":
                from .i18n import tr
                note+=" "+tr("finding.profile.single_cell",locale=locale)
            else:note+=" Each occupied calendar cell represents its corresponding source observation."
        else:
            if locale!="en":
                from .i18n import tr
                from .i18n.explorer import label as local_label
                note+=" "+tr("finding.profile.cell_stat",locale=locale,stat=local_label(args[2],locale),comparison=local_label(args[1],locale))
            else:note+=f" Cell statistic: {args[2]}; comparison: {args[1]}."
    if route=="duration" and any(getattr(t,"name","")=="Quantiles" for t in fig.data):
        from .p4_design_charts import DESIGN_NOTE
        if localized:
            from .i18n import tr
            note+=" "+tr("finding.profile.quantile_full",locale=locale)
        else:note+=" "+DESIGN_NOTE
    if route in ("duration","histogram","box","violin") and args and args[0]=="wet":
        note+=" The distribution contains positive precipitation intervals."
    if route=="occurrence" and args:
        from .occurrence_reference import reference_note
        from .aggregations import native_interval_hours
        meta=fig.layout.meta if isinstance(fig.layout.meta,dict) else {}
        reference=reference_note(column,meta.get("occurrence_edges",()),basis=args[0],
                                 daily_stat=args[1] if len(args)>1 else "Mean",
                                 interval_hours=native_interval_hours(df))
        if reference:note+=" "+reference
        if not family.startswith(("Temperature","Humidity")):note+=" Classes are disjoint; "+("percentages use valid observations per period." if args[0]=="Percentage" else
            f"complete days use the {str(args[1]).lower()} statistic." if args[0]=="Days" and len(args)>1 else "class hours retain physical observation duration.")
    if route=="occurrence" and column=="diffuse_radiation_fraction_pct" and args and args[0]=="Days":
        note+=" Complete days with positive GHI and complete coincident daylight DHI define the daily fraction statistic."
    return note.strip()


def _quantity_physics(df,column):
    from .humidity_findings import _physical_context
    return _physical_context(df,column)
