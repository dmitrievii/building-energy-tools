"""R2.23 E2A: Wind/NV display labels; canonical options remain unchanged."""
from .translator import tr
from .explorer import calendar_label

LABELS = {
    "Wind and ventilation climate": "wind.heading",
    "Wind variable explorer": "wind.analysis.explorer",
    "Wind rose": "wind.analysis.rose",
    "Wind persistence and calm periods": "wind.analysis.persistence",
    "Climate-responsive ventilation orientation": "wind.analysis.orientation",
    "No usable wind observations are available in the selected interval.": "wind.empty",
    "Wind dataset": "wind.dataset",
    "Mean wind": "wind.mean",
    "Maximum gust": "wind.gust",
    "Time aggregation": "wind.aggregation",
    "Monthly panel (12 months)": "wind.monthly_panel",
    "Day-night filter": "wind.daynight",
    "Use the existing analysis-clock periods: day 07:00–19:59; night 20:00–06:59.": "wind.daynight_help",
    "Night": "wind.night",
    "Class distribution": "wind.class_distribution",
    "Directional mean": "wind.directional_mean",
    "Directional exposure": "wind.directional_exposure",
    "Radial quantity": "wind.radial",
    "Colour mapped quantity": "wind.colour_quantity",
    "Mean wind speed": "wind.mean_speed",
    "Wind-driven rain exposure": "wind.rain_exposure",
    "Dynamic pressure potential": "wind.dynamic_pressure",
    "Absolute humidity": "wind.absolute_humidity",
    "Wind gust speed": "wind.gust_speed",
    "Wind gust direction": "wind.gust_direction",
    "Class boundaries": "wind.class_boundaries",
    "Class limits (comma-separated)": "wind.class_limits",
    "Fixed physical limits allow comparison across months and climates. Edit to customize.": "wind.class_help",
    "Natural ventilation and night flushing": "nv.heading",
    "Adjust the outdoor-air suitability limits and inspect when window ventilation is climatically possible.": "nv.intro",
    "Minimum outdoor temperature [°C]": "nv.minimum_temperature",
    "Maximum outdoor temperature [°C]": "nv.maximum_temperature",
    "Maximum humidity ratio [g/kg]": "nv.maximum_humidity",
    "Occupied hours only": "nv.occupied_only",
    "Occupied start hour": "nv.occupied_start",
    "Occupied end hour": "nv.occupied_end",
    "Weekdays only": "nv.weekdays",
    "Use wind-speed limits": "nv.wind_limits",
    "Requires measured/available wind speed in the active climate dataset.": "nv.wind_help",
    "Minimum wind speed [m/s]": "nv.minimum_wind",
    "Maximum wind speed [m/s]": "nv.maximum_wind",
    "Check the temperature, humidity and wind limits.": "nv.invalid_limits",
    "Climate screening stages": "nv.analysis.screen",
    "Reference eligibility": "nv.analysis.reference",
    "Suitable hours by aggregation": "nv.analysis.suitable",
    "Cumulative suitable hours": "nv.analysis.cumulative",
    "Daily suitable-hours duration curve": "nv.analysis.duration",
    "Rejected reasons": "nv.analysis.reasons",
    "Psychrometric NV overlay": "nv.analysis.psychrometric",
    "Night-flushing potential": "nv.analysis.night",
    "Continuous ventilation periods": "nv.analysis.continuous",
    "Threshold sensitivity": "nv.analysis.sensitivity",
    "Temperature–wind suitability": "nv.analysis.temp_wind",
    "Directional analysis": "nv.analysis.direction",
    "Natural ventilation suitability": "nv.suitability",
    "Annual": "period.annual",
    "Monthly": "period.monthly",
    "Month": "explorer.month",
    "Day": "explorer.day",
    "Period": "temperature.degree.period",
    "Chart type": "explorer.chart_type",
    "Analysis type": "common.analysis_type",
    "Hours": "explorer.hours",
    "Percentage": "explorer.percentage",
    "Wind speed": "quantity.wind_speed",
    "Wind direction": "quantity.wind_direction",
    "Temperature": "nav.temperature",
    "Relative humidity": "quantity.relative_humidity",
    "Humidity ratio": "quantity.humidity_ratio",
    "Enthalpy": "quantity.enthalpy",
    "Heat map": "explorer.heatmap"
}
LABELS.update({
    "Classes": "wind.rose.classes",
    "Radius": "wind.rose.radius",
    "Valid hours": "wind.rose.valid_hours",
    "All hours": "wind.rose.all_hours",
    "All 12 months": "wind.rose.all_months",
    "No data": "wind.rose.no_data",
    "No coincident non-calm wind observations support the selected quantities.": "wind.rose.no_coincident",
    "Percentages use all classified non-calm hours as their denominator. Colours distinguish mutually exclusive classes.": "wind.rose.class_method",
    "The mean ½ρv² index ranks incoming sectors by wind-pressure potential.": "wind.rose.pressure_method",
    "Each month uses its valid coincident non-calm records. Percentage is normalized separately by month; hours preserve physical source duration. Calendar months pool selected years. All panels share the radial range and colour mapping.": "wind.rose.panel_method",
    "Meteorological FROM sectors identify candidate windward façades and opposing exhaust orientations for subsequent building-specific cross-ventilation assessment.": "wind.rose.design",
    "Maximum gust speed is paired with the direction of the governing gust. This describes short-duration exposure and façade protection priorities.": "wind.rose.gust_note",
    "Wind directions are meteorological FROM directions: E / 90° indicates wind coming from the east.": "wind.rose.from_note",
    "Fixed analysis-clock hours: Day 07:00–19:59; Night 20:00–06:59.": "wind.rose.daynight_note",
    "Directional class data": "wind.rose.class_data",
    "Monthly directional class data": "wind.rose.monthly_class_data",
    "No valid month labels are available for the selected wind observations.": "wind.rose.empty_month",
    "No records match the selected wind-rose month and day/night period.": "wind.rose.empty_period",
    "No paired speed and direction observations match the selected wind-rose period.": "wind.rose.empty_pair"
})


def label(value, locale):
    key = LABELS.get(value)
    if value in ("Eligible hours","Suitable","Not suitable"):
        return tr("nv.ext."+{"Eligible hours":"eligible_hours","Suitable":"suitable","Not suitable":"unsuitable"}[value],locale=locale)
    return tr(key, locale=locale) if key else calendar_label(value, locale)


# Structured wind-rose messages are based on the canonical directional ledgers.
# The displayed compass labels are not used in numerical grouping or indexing.
def compass_label(value, locale):
    from ..directional_climate import COMPASS
    return tr(f"wind.compass.s{COMPASS.index(value)}", locale=locale) if value in COMPASS else value


def sector_label(angle, locale):
    from ..directional_climate import COMPASS
    return compass_label(COMPASS[int(round(float(angle)/22.5)) % 16], locale)


def rose_number(value, locale, decimals=1):
    from .formatting import format_number
    return format_number(float(value), locale=locale, decimals=decimals, grouping=True)


def rose_period(month, period, locale):
    return label(month, locale) + " · " + label(period or "All hours", locale)


def rose_display(fig, *, locale, dataset, radial, colour, period, classes=False, table=None, tables=None):
    """Translate presentation and interpretation, retaining numeric arrays, bins and colours."""
    from ..directional_climate import RADIAL_UNITS, COMPASS
    from .explorer import CAPTURE_LOCALE, class_label
    from .temperature_specific import mark_specific

    def msg(key, **values):
        return tr("wind.rose." + key, locale=locale, **values)

    def number(value, decimals=1):
        return rose_number(value, locale, decimals)

    values = {"dataset": label(dataset, locale), "period": period}
    if classes:
        title_key = "wind.rose.class_title"
        values["quantity"] = label(colour, locale)
    else:
        title_key = "wind.rose.panel_title" if tables is not None else "wind.rose.direction_title"
        values["radial"] = label(radial, locale)
        if tables is not None:
            values["quantity"] = label(colour, locale)
    # The canonical title remains available for chart identification and user overrides.
    mark_specific(fig, locale=locale, title_key=title_key, title_values=values)
    meta = dict(fig.layout.meta or {})
    meta[CAPTURE_LOCALE] = locale
    meta["ige_i18n_interpretation_locale"] = locale
    meta["ige_wind_rose_locale"] = locale
    fig.update_layout(meta=meta)
    for name in tuple(fig.layout._props):
        if name.startswith("polar") and (name == "polar" or name[5:].isdigit()):
            axis = getattr(fig.layout, name).angularaxis
            if axis.ticktext is not None:
                axis.ticktext = [compass_label(v, locale) for v in axis.ticktext]

    if classes:
        if tables is not None:
            fig.layout.legend.title.text = label(colour, locale) + " · " + msg("classes") + " · " + msg("radius") + " [" + RADIAL_UNITS[radial] + "]"
        else:
            fig.layout.legend.title.text = label(colour, locale)
    for trace in fig.data:
        if trace.hoverinfo == "skip":
            continue
        if classes:
            old = str(trace.name or "")
            shown = label(old,locale) if old in ("Suitable","Not suitable") else class_label(old, locale)
            trace.name = shown
            trace.hovertext = [compass_label(v, locale) for v in COMPASS]
            trace.hovertemplate = "%{hovertext}<br>" + shown + "<br>%{r:.2f} " + RADIAL_UNITS[radial] + "<extra></extra>"
        else:
            unit = trace.marker.colorbar.title.text.rsplit(" [", 1)[-1].rstrip("]")
            trace.marker.colorbar.title.text = label(colour, locale) + " [" + unit + "]"
            trace.hovertext = [compass_label(v, locale) for v in COMPASS]
            trace.hovertemplate = ("%{hovertext}<br>" + msg("radius") + ": %{r:.3g} " + RADIAL_UNITS[radial] +
                "<br>" + label(colour, locale) + ": %{customdata[1]:.2f} " + unit +
                "<br>" + msg("valid_hours") + ": %{customdata[2]:.1f}<extra></extra>")
    if tables is not None:
        from ..directional_climate import reflow_monthly_wind_roses
        # The same locale is retained when the report reflows the twelve panels.
        reflow_monthly_wind_roses(fig)
        months = sorted(tables)
        total = sum(float(t.attrs["valid_hours"] if classes else t.valid_hours.sum()) for t in tables.values())
        def leader(month):
            t = tables[month]
            return sector_label((t.sum(axis=1) if classes else t.radius.where(t.valid_hours > 0)).idxmax(), locale)
        note = msg("panel_finding", months=number(len(months), 0), hours=number(total),
                   first_month=tr(f"calendar.month_{months[0]}_long", locale=locale), first_sector=leader(months[0]),
                   last_month=tr(f"calendar.month_{months[-1]}_long", locale=locale), last_sector=leader(months[-1]))
        note += " " + msg("panel_method")
    elif classes:
        totals = table.sum(axis=0)
        sectors = table.sum(axis=1)
        if float(totals.sum()) <= 0:
            note = msg("no_coincident")
        else:
            cls = totals.idxmax()
            note = msg("class_finding", sector=sector_label(sectors.idxmax(), locale),
                       direction_share=number(100*sectors.max()/sectors.sum()), quantity=label(colour, locale),
                       class_name=label(cls,locale) if cls in ("Suitable","Not suitable") else class_label(f"{cls} {table.attrs['unit']}".strip(), locale),
                       class_share=number(100*totals.max()/totals.sum()), hours=number(table.attrs["valid_hours"]))
            note += " " + msg("class_method")
    else:
        valid = table.loc[table.valid_hours > 0].dropna(subset=["radius"])
        if valid.empty:
            note = msg("no_coincident")
        else:
            row = valid.loc[valid.radius.idxmax()]
            common = dict(sector=compass_label(row.direction, locale), value=number(row.radius, 2)+" "+RADIAL_UNITS[radial],
                          hours=number(valid.valid_hours.sum()))
            if colour == "Wind-driven rain exposure":
                note = msg("rain_finding", **common)
            else:
                note = msg("direction_finding", radial=label(radial, locale), quantity=label(colour, locale), **common)
            if radial == "Dynamic pressure potential":
                note += " " + msg("pressure_method")
    if dataset == "Maximum gust":
        note += " " + msg("gust_note")
    else:
        note += " " + msg("design")
    return fig, note


WIND_COLUMNS = frozenset(("wind_speed_m_s","wind_direction_deg","wind_gust_speed_m_s","wind_gust_direction_deg"))


def wind_explorer_finding(df, fig, route, column, locale, args=()):
    """Render structured source and plotted evidence without changing the chart."""
    import numpy as np
    import pandas as pd
    from ..wind_findings import _numeric, _sector_number, _sector_text
    from ..aggregations import native_interval_hours, _circular_mean_degrees
    from .scientific import hours, number, threshold, quantity_label
    from .explorer import class_label, label
    def msg(key, **values):
        return tr("wind.explorer."+key, locale=locale, **values)
    quantity=quantity_label(column,locale)
    gust=column in ("wind_gust_speed_m_s","wind_gust_direction_deg")
    bearing="direction" in column
    v=_numeric(df,column)
    v=v[v.between(0,360) if bearing else v.ge(0)].dropna()
    if v.empty:return msg("empty",quantity=quantity)
    monthly=str(df.attrs.get("canonical_native_resolution","")).lower()=="monthly"
    if bearing:
        note=msg("direction",quantity=quantity,count=hours(len(v),locale))
        if not gust:
            mean=_circular_mean_degrees(v)
            note+=" "+(msg("circular_mean",angle=number(round(mean,1)%360,locale)) if np.isfinite(mean) else msg("undefined"))
    elif monthly:
        note=msg("native",quantity=quantity,count=hours(len(v),locale),low=number(v.min(),locale),high=number(v.max(),locale))
    else:
        dt=native_interval_hours(df)
        note=msg("speed",quantity=quantity,hours=hours(len(v)*dt,locale),mean=number(v.mean(),locale),zero=hours(v.eq(0).sum()*dt,locale),weak=hours(v.le(.5).sum()*dt,locale))
        if route in ("duration","histogram","box","violin"):
            note+=" "+msg("quantiles",p05=number(v.quantile(.05),locale),median=number(v.median(),locale),p95=number(v.quantile(.95),locale),hours=hours(v.gt(2).sum()*dt,locale))
        if route=="duration":note+=" "+msg("duration")
        if route=="persistence":
            limit=float(args[0]) if args else .5
            above=bool(args[1]) if len(args)>1 else False
            matches=v.ge(limit) if above else v.le(limit)
            note+=" "+msg("above" if above else "below",hours=hours(matches.sum()*dt,locale),limit=threshold(limit,locale))
        if route in ("profile","percentile","time_series","native","time series / profile","heatmap","diurnal") and fig is not None:
            plotted=[]
            for trace in fig.data:
                vals=getattr(trace,"z",None) if route=="heatmap" else getattr(trace,"y",None)
                if vals is None:continue
                numeric=pd.to_numeric(pd.Series(np.asarray(vals,dtype=object).ravel()),errors="coerce").dropna()
                plotted.extend(numeric[np.isfinite(numeric)].tolist())
            if plotted:note+=" "+msg("range",low=number(min(plotted),locale),high=number(max(plotted),locale))
        if route=="occurrence" and fig is not None:
            basis=args[0] if args else "Hours"
            totals=[]
            for trace in fig.data:
                vals=getattr(trace,"y",None)
                if vals is None:continue
                a=pd.to_numeric(pd.Series(list(vals)),errors="coerce").dropna()
                if len(a):totals.append((float(a.mean() if basis=="Percentage" else a.sum()),str(trace.name or "")))
            if totals:note+=" "+msg("occurrence",class_name=class_label(max(totals,key=lambda t:t[0])[1],locale))
            note+=" "+msg("classes")
            if basis=="Days":
                note+=" "+tr("finding.extended.occurrence_days",locale=locale,stat=label(args[1] if len(args)>1 else "Mean",locale))
            else:note+=" "+tr("finding.extended.occurrence_pct" if basis=="Percentage" else "finding.extended.occurrence_hours",locale=locale)
    if not monthly:
        speed=_numeric(df,"wind_gust_speed_m_s" if gust else "wind_speed_m_s")
        direction=_numeric(df,"wind_gust_direction_deg" if gust else "wind_direction_deg")
        mask=speed.gt(0)&direction.between(0,360)
        if mask.any():
            counts=_sector_number(direction.loc[mask]).value_counts()
            dt=native_interval_hours(df)
            note+=" "+msg("sector",sector=compass_label(_sector_text(counts.idxmax()),locale),hours=hours(counts.max()*dt,locale),total=hours(mask.sum()*dt,locale))
    return note+" "+tr("wind.rose.gust_note" if gust else "wind.rose.design",locale=locale)


def orientation_text(key,locale,**values):
    return tr("wind.orientation."+key,locale=locale,**values)


def orientation_display(fig,summary,sectors,locale,*,limit,rain_limit=None,temp_range=None,humidity_limit=None):
    from .chart_identity import freeze_chart_identity
    freeze_chart_identity(fig)
    """Localize the view using the already calculated monthly and sector ledgers."""
    from .temperature_specific import mark_specific
    from .scientific import hours,number,threshold,mark_narrative
    from ..wind_findings import opposite_sector, COMPASS
    def msg(key,**values):return orientation_text(key,locale,**values)
    def month(m,short=False):return tr(f"calendar.month_{int(m)}_"+("short" if short else "long"),locale=locale)
    def direction(s):return compass_label(s,locale)
    valid=float(summary.valid_source_hours.sum())
    selected=float(summary.selected_directional_hours.sum())
    low=float(summary.low_wind_hours.sum())
    note=msg("screen",limit=threshold(limit,locale),selected=hours(selected,locale),total=hours(valid,locale))
    if rain_limit is not None:note+=" "+msg("screen_rain",value=threshold(rain_limit,locale))
    if temp_range is not None:note+=" "+msg("screen_temp",lo=threshold(temp_range[0],locale),hi=threshold(temp_range[1],locale))
    if humidity_limit is not None:note+=" "+msg("screen_humidity",value=threshold(humidity_limit,locale))
    if selected>0:
        ranked=sectors.groupby("sector",sort=False).selected_hours.sum().sort_values(ascending=False)
        leader=str(ranked.index[0])
        note+=" "+msg("leader",sector=direction(leader),hours=hours(ranked.iloc[0],locale),opposite=direction(opposite_sector(leader)))
        if len(ranked)>1 and ranked.iloc[1]>0:
            note+=" "+msg("runner",sector=direction(str(ranked.index[1])),hours=hours(ranked.iloc[1],locale))
        for block in ((12,1,2,3),(6,7,8)):
            piece=sectors.loc[sectors.month.isin(block)].groupby("sector").selected_hours.sum().sort_values(ascending=False)
            if not piece.empty and piece.iloc[0]>0:
                sector=str(piece.index[0])
                note+=" "+msg("season",period=month(block[0],True)+"–"+month(block[-1],True),sector=direction(sector),hours=hours(piece.iloc[0],locale),opposite=direction(opposite_sector(sector)))
    else:note+=" "+msg("zero")
    observed=summary.loc[summary.valid_source_hours>0]
    if not observed.empty:
        worst=observed.sort_values("low_wind_pct_of_valid",ascending=False).iloc[0]
        note+=" "+msg("low",hours=hours(low,locale),share=number(100*low/valid,locale),month=month(worst.month),peak=number(worst.low_wind_pct_of_valid,locale))
    missing=float(summary.direction_missing_hours.sum())
    if missing>0:note+=" "+msg("missing",hours=hours(missing,locale))
    if selected>0:note+=" "+msg("design")
    note+=" "+msg("method")
    if locale!="en":
        # Coordinates remain canonical; only tick labels and hover text change.
        x=list(COMPASS)+["≤ speed limit"]
        shown=[direction(v) for v in COMPASS]+[msg("low_column")]
        fig.update_xaxes(tickmode="array",tickvals=x,ticktext=shown)
        fig.update_yaxes(tickmode="array",tickvals=list(range(1,13)),ticktext=[month(m,True) for m in range(1,13)])
        trace=fig.data[0]
        trace.colorbar.title.text=msg("color")
        trace.text=[[month(m)+" · "+v for v in shown] for m in summary.month]
        trace.hovertemplate="%{text}<br>%{z:.1f}%<extra></extra>"
        mark_specific(fig,locale=locale,title_key="wind.orientation.title",labels={
            "Meteorological FROM sector; low-wind column is directionless":msg("axis"),
            "Month":tr("explorer.month",locale=locale)})
        mark_narrative(fig,locale)
    return fig,note


def orientation_table(table,locale):
    """Return display-only table copy; never change the canonical ledgers."""
    if locale=="en":return table
    copy=table.copy()
    if "month" in copy:
        copy["month"]=copy.month.map(lambda m:tr(f"calendar.month_{int(m)}_long",locale=locale))
    for col in ("sector","leading_from","candidate_opposite"):
        if col in copy:
            copy[col]=copy[col].map(lambda v:orientation_text("na",locale) if v=="n/a" else compass_label(v,locale))
    names={col:orientation_text(col,locale) for col in copy.columns if col not in ("month",)}
    if "month" in copy:names["month"]=tr("explorer.month",locale=locale)
    return copy.rename(columns=names)


def directional_class_display_table(table,locale):
    """Display copy: preserve sector index values, bins, units and canonical data."""
    if locale=="en":return table
    from .explorer import class_label
    shown=table.rename(columns=lambda c:label(c,locale) if c in ("Suitable","Not suitable") else class_label(str(c),locale))
    if shown.index.nlevels==2:
        shown.index=shown.index.set_names([tr("explorer.month",locale=locale),tr("wind.orientation.bearing_deg",locale=locale)])
    else:
        shown.index=shown.index.rename(tr("wind.orientation.bearing_deg",locale=locale))
    return shown
