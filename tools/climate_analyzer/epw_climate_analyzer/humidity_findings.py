"""R2.2 figure-specific humidity and psychrometric interpretation.

These deterministic descriptions refer to the displayed statistic, the selected
source data, and explicitly stated screening assumptions. Outdoor climatic
potential is never promoted to indoor comfort, condensation, economizer hours,
or building energy demand without a building/plant model.
"""
from __future__ import annotations

import calendar
from .i18n import tr as translate
import numpy as np
import pandas as pd
from .aggregations import native_interval_hours
from .period_display import format_plotted_time
from .profile_interpretation import canonical_profile_kind, profile_band, profile_centre
from .interpretations import _fmt, _fmt_hours, _duration_hours_from_count

RH = "relative_humidity_pct"
W = "humidity_ratio_g_kg"
T = "dry_bulb_temperature_c"
DP = "dew_point_temperature_c"
WB = "wet_bulb_temperature_c"
H = "moist_air_enthalpy_kj_kg"
SV = "specific_volume_m3_kg"
RHO = "moist_air_density_kg_m3"
P = "atmospheric_station_pressure_pa"

UNITS = {
    RH: "%", W: "g/kg dry air", DP: "°C", WB: "°C",
    H: "kJ/kg dry air", SV: "m³/kg dry air", RHO: "kg/m³", P: "Pa",
}
LABELS = {
    RH: "relative humidity", W: "humidity ratio", DP: "dew-point temperature",
    WB: "wet-bulb temperature", H: "moist-air enthalpy", SV: "specific volume",
    RHO: "moist-air density", P: "station pressure",
}


def numeric(df, column):
    if column not in df:
        return pd.Series(dtype=float, index=df.index)
    from .aggregations import finite_observations
    return finite_observations(df[column], lower=0 if column in (RH,W) else None, upper=100 if column==RH else None)


def _plotted_series(fig, preferred=None):
    """Find a plotted numeric ordinate; ignore auxiliary markers when possible."""
    if fig is None:
        return pd.Series(dtype=float), []
    for tr in getattr(fig, "data", ()):
        name = str(getattr(tr, "name", "") or "")
        if preferred is not None and preferred.lower() not in name.lower():
            continue
        if preferred is None and any(k in name.lower() for k in ("quantile marker", "threshold")):
            continue
        raw = getattr(tr, "y", None)
        if raw is None:
            continue
        arr = np.asarray(raw, dtype=object)
        if arr.ndim != 1 or not arr.size:
            continue
        values = pd.to_numeric(pd.Series(arr), errors="coerce")
        if not values.notna().any():
            continue
        xs = getattr(tr, "x", None)
        return values, list(xs) if xs is not None else []
    return pd.Series(dtype=float), []


def _coincident(df, *columns):
    if not all(c in df for c in columns):
        return pd.DataFrame(columns=columns)
    return pd.DataFrame({c: numeric(df, c) for c in columns}, index=df.index).dropna()


def _physical_context(df, column):
    """One physical implication specific to the measured quantity."""
    v = numeric(df, column).dropna()
    if v.empty:
        return ""
    if column == RH:
        both = _coincident(df, RH, W)
        if not both.empty:
            high_rh = both[RH] >= 80.
            low_w = both[W] < 9.
            n = _duration_hours_from_count(df, int((high_rh & low_w).sum()))
            return (f"{_fmt_hours(n)} h have RH ≥80% while humidity ratio is below "
                    "the 9 g/kg reference. The combination shows how high relative humidity can coincide with modest water-vapour content.")
        return "Relative humidity indicates proximity to saturation at the prevailing air temperature; humidity ratio quantifies the associated water-vapour content."
    if column == W:
        hours = _duration_hours_from_count(df, int((v > 10.).sum()))
        return (f"{_fmt_hours(hours)} h exceed 10 g/kg of dry air. This identifies hours of elevated outdoor water-vapour content relevant to ventilation-air moisture control.")
    if column == DP:
        return (
            "Dew point is the temperature at which outdoor air reaches saturation "
            "when cooled at unchanged water-vapour content and pressure. "
            "Water vapour can condense on a surface colder than the dew point "
            "of the air in contact with it."
        )
    if column == WB:
        paired = _coincident(df, T, WB)
        if not paired.empty:
            depression = paired[T] - paired[WB]
            return (f"Median wet-bulb depression (dry-bulb minus wet-bulb temperature): "
                    f"{_fmt(depression.median())} K. The depression quantifies the outdoor-air potential for evaporative cooling, strongest when the wet-bulb temperature is well below dry-bulb temperature.")
        return "Wet-bulb depression is informative for evaporative cooling potential."
    if column == H:
        h = _duration_hours_from_count(df, int((v > 55.).sum()))
        return (f"{_fmt_hours(h)} h exceed the 55 kJ/kg dry-air reference. Comparing outdoor and return-air enthalpy with moisture limits can identify opportunities for air-side economizer operation.")
    if column == SV:
        return ("Specific volume is per kilogram of dry air; converting an outdoor-air "
                "volume flow to dry-air mass flow also requires the actual air state.")
    if column == RHO:
        return ("Moist-air density is total moist-air mass per actual air volume. "
                "Its relation to dry-air specific volume also reflects the water-vapour contribution to total moist-air mass.")
    if column == P:
        return ("Station pressure describes the outdoor thermodynamic reference state. "
                "It supplies the local atmospheric reference for thermodynamic and psychrometric calculations.")
    return ""


def humidity_figure_interpretation(
    df, fig, kind, *, column="", title="", args=(),
    surface_c=15., airflow_m3_h=1000., target_g_kg=9., locale="en", show_overlay=True,
):
    """Plot-aware interpretation shared by Streamlit, the atlas, and reports."""
    kind = str(kind).lower()
    label = str(title or getattr(getattr(getattr(fig, "layout", None), "title", None), "text", "") or "")
    caption = label.lower()
    args = tuple(args or ())
    kind = canonical_profile_kind(kind,label,args)

    if kind == "psychrometric":
        paired = _coincident(df, T, W, H)
        if paired.empty:
            if locale!="en":
                from .i18n import tr
                return tr("finding.psych.empty",locale=locale)
            return "No coincident temperature, humidity-ratio and enthalpy states are available."
        n = len(paired)
        high_w = _duration_hours_from_count(df, int((paired[W] > 10.).sum()))
        high_h = _duration_hours_from_count(df, int((paired[H] > 55.).sum()))
        if locale!="en":
            from .i18n.humidity import psych_finding
            return psych_finding(paired,high_w,high_h,caption,locale,show_overlay=show_overlay)
        axes = "moisture content versus enthalpy" if "i-d" in caption else "dry-bulb temperature versus moisture content"
        if "climate zone" in caption or "contour" in caption:
            view = ("The density contour encloses the selected fraction of a smoothed "
                    "joint occurrence distribution, highlighting the most frequent combinations of temperature and moisture. ")
        elif "distribution grid" in caption:
            view = ("Grid-cell frequencies follow the displayed temperature and RH bins, "
                    "highlighting how frequently the outdoor atmosphere occupies each temperature and moisture interval. ")
        else:
            view = "Points represent paired outdoor weather observations. "
        return (
            f"Outdoor psychrometric state ({axes}; {n:,} valid intervals): humidity ratio "
            f"{_fmt(paired[W].min())}–{_fmt(paired[W].max())} g/kg dry air. "
            f"{_fmt_hours(high_w)} h exceed 10 g/kg and {_fmt_hours(high_h)} h exceed 55 kJ/kg dry air. "
            + view +
            ("The bioclimatic overlays identify candidate passive strategies associated with each outdoor-air state. The overlap of zones reveals periods when several strategies can be considered." if show_overlay else "")
        )

    if kind == "condensation":
        dew = numeric(df, DP).dropna()
        if dew.empty:
            if locale!="en":
                from .i18n import tr
                return tr("humidity.cond.empty",locale=locale)
            return "No valid outdoor dew-point values for the selected interval."
        from .aggregations import observation_probability, threshold_observations
        stats = observation_probability(threshold_observations(numeric(df,DP),float(surface_c),inclusive=True))
        n = _duration_hours_from_count(df, int(stats["exceeding"]))
        if locale!="en":
            from .i18n import tr
            from .i18n.scientific import hours,threshold
            return tr("finding.humidity.cond",locale=locale,surface=threshold(surface_c,locale),hours=hours(n,locale))
        return (
            f"For the reference surface temperature of {surface_c:g} °C, "
            f"the outdoor dew point reaches or exceeds the surface temperature "
            f"for {_fmt_hours(n)} h of selected observations. "
            "Air contacting the reference surface can reach saturation; when "
            "its dew point exceeds the surface temperature, condensation can occur."
        )

    if kind == "moisture":
        paired = _coincident(df, W, SV)
        paired = paired.loc[paired[SV].gt(0) & paired[W].ge(0)]
        if paired.empty:
            if locale!="en":
                from .i18n import tr
                return tr("humidity.load.empty",locale=locale)
            return "Valid humidity ratio and dry-air specific volume are required."
        from .p3_comfort import moisture_loads
        loads = moisture_loads(df, airflow=airflow_m3_h, target=target_g_kg)
        high = float(loads["Dehumidification"].sum())
        low = float(loads["Humidification"].sum())
        if locale!="en":
            from .i18n import tr,format_number
            from .i18n.scientific import number,threshold
            return tr("finding.humidity.load",locale=locale,flow=format_number(airflow_m3_h,locale=locale,decimals=0,grouping=True),target=threshold(target_g_kg,locale),removal=number(high,locale),addition=number(low,locale))
        return (
            f"For an outdoor volume flow of {airflow_m3_h:,.0f} m³/h and target "
            f"{target_g_kg:g} g/kg dry air, the weather-only water-mass differences are "
            f"{high:,.1f} kg removal and {low:,.1f} kg addition over the selected intervals. "
            "The result quantifies the water mass needed to bring the specified outdoor airflow to the selected humidity ratio."
        )

    if kind == "persistence":
        threshold, above, _ = (args + (80., True, ""))[:3] if args else (80., True, "")
        column = column or RH
        from .p4_extremes import valid_values
        v = valid_values(df,column,True).dropna()
        n = _duration_hours_from_count(
            df, int((v >= float(threshold) if above else v <= float(threshold)).sum()))
        if locale!="en":
            from .i18n import tr
            from .i18n.scientific import hours,threshold as fmt_threshold,moisture_context
            return tr("finding.humidity.persistence",locale=locale,hours=hours(n,locale),comparator="≥" if above else "≤",threshold=fmt_threshold(threshold,locale),unit=UNITS.get(column,""))+" "+moisture_context(df,column,locale)
        return (
            f"{_fmt_hours(n)} observed hours meet the selected "
            f"{'≥' if above else '≤'} {threshold:g} {UNITS.get(column, '')} condition. "
            "Continuous runs show how long the humidity condition persists during the selected observation period. "
            + _physical_context(df, column)
        )

    if kind == "threshold":
        threshold = float(args[0]) if args else 10.
        comparator = str(args[1]) if len(args) > 1 else ">"
        v = numeric(df,column).dropna()
        if v.empty:
            if locale!="en":
                from .i18n import tr
                from .i18n.scientific import quantity_label
                return tr("finding.moisture.no_data",locale=locale,quantity=quantity_label(column,locale))
            return "No valid observations for the selected moisture threshold."
        if comparator == ">=": match = v >= threshold
        elif comparator == "<": match = v < threshold
        elif comparator == "<=": match = v <= threshold
        else: match = v > threshold
        from .aggregations import observation_probability
        stats = observation_probability(match)
        n = int(stats["exceeding"])
        hours = _duration_hours_from_count(df,n)
        if locale!="en":
            from .i18n import tr,format_number
            from .i18n.scientific import quantity_label,number,hours as fmt_hours,threshold as fmt_threshold,moisture_context
            return tr("finding.humidity.threshold",locale=locale,quantity=quantity_label(column,locale),comparator=comparator,threshold=fmt_threshold(threshold,locale),unit=UNITS.get(column,""),hours=fmt_hours(hours,locale),share=number(100*stats['probability'],locale),count=format_number(len(v),locale=locale,decimals=0,grouping=True))+" "+moisture_context(df,column,locale)
        return (f"Selected outdoor {LABELS.get(column,column)} "
                f"{comparator} {threshold:g} {UNITS.get(column,'')}: "
                f"{_fmt_hours(hours)} h ({100*stats['probability']:.1f}% of {len(v):,} valid records). "
                "The percentage and hours describe the frequency of the selected atmospheric moisture condition. "+_physical_context(df,column))

    if kind == "scatter":
        xcol, ycol = (str(args[0]),str(args[1])) if len(args)>1 else (T,W)
        pair = _coincident(df,xcol,ycol)
        if len(pair)<3:
            if locale!="en":
                from .i18n import tr
                return tr("finding.humidity.scatter_empty",locale=locale)
            return "Insufficient coincident observations for the selected relationship."
        corr = pair[xcol].corr(pair[ycol]) if xcol != ycol else 1.
        if locale!="en":
            from .i18n import tr,format_number
            from .i18n.scientific import quantity_label,moisture_context
            if not np.isfinite(corr):return tr("finding.humidity.pearson_undefined",locale=locale)+" "+moisture_context(df,ycol,locale)
            return (tr("finding.humidity.scatter",locale=locale,count=format_number(len(pair),locale=locale,decimals=0,grouping=True),x=quantity_label(xcol,locale),y=quantity_label(ycol,locale),r=format_number(float(corr),locale=locale,decimals=2))+" "+moisture_context(df,ycol,locale)).strip()
        return (f"{len(pair):,} paired outdoor observations: "
                f"{LABELS.get(xcol,xcol)} versus {LABELS.get(ycol,ycol)}, "
                f"sample Pearson r = {_fmt(corr,2)}. "
                "The paired distribution reveals how temperature and moisture vary together through the selected period. "
                +_physical_context(df,ycol))

    from .i18n.scientific import HUMIDITY_COLUMNS,quantity_label
    admitted_columns={DP,WB}|HUMIDITY_COLUMNS
    if not column:
        return "No physical quantity was selected for interpretation."
    v = numeric(df, column).dropna()
    if v.empty:
        if locale!="en" and column in admitted_columns:
            from .i18n import tr
            return tr("finding.moisture.no_data",locale=locale,quantity=quantity_label(column,locale))
        return f"No valid {LABELS.get(column, column)} observations support this plot."
    unit = UNITS.get(column, "")
    name = LABELS.get(column, column)
    from .i18n.formatting import format_number
    def fmt(value, digits=None):
        precision = digits if digits is not None else (3 if column in (SV,RHO) else 1)
        return format_number(float(value),locale=locale,decimals=precision,grouping=True) if np.isfinite(value) else "n/a"
    context = _physical_context(df, column)
    hours = _duration_hours_from_count(df, len(v))
    localized=locale!="en" and column in admitted_columns
    if localized:
        from .i18n import tr as translate_message
        from .i18n.scientific import quantity_label,moisture_context,number,when,hours as local_hours
        quantity=quantity_label(column,locale)
        context=moisture_context(df,column,locale)
        def msg(key,**values):return translate_message("finding.moisture."+key,locale=locale,**values)
        def n(value):return fmt(value)
        def quantiles():return dict(p05=n(v.quantile(.05)),median=n(v.median()),p95=n(v.quantile(.95)))

    if kind in ("time_series", "native"):
        # Actual source observations are plotted on a chronological x axis.
        # Interpret their extrema in time rather than reusing a timeless
        # distribution description (also used in HTML/PDF via this function).
        low,high=v.idxmin(),v.idxmax()
        calculated=column==WB and df.attrs.get("calculated_wet_bulb",False)
        if localized:
            text=msg("native_calculated" if calculated else "native",quantity=quantity,hours=local_hours(hours,locale),mean=n(v.mean()),low=n(v.min()),high=n(v.max()),unit=unit,**quantiles())
            if isinstance(v.index,pd.DatetimeIndex):
                from .period_display import format_timestamp,source_year
                text+=" "+msg("timing",low=n(v.min()),high=n(v.max()),unit=unit,low_at=when(format_timestamp(low,multiple_years=source_year(df) is None,with_time=True),locale),high_at=when(format_timestamp(high,multiple_years=source_year(df) is None,with_time=True),locale))
            return text+" "+context
        coverage=(
            f"{len(v):,} valid source values representing {_fmt_hours(hours)} h"
            if not np.isclose(native_interval_hours(df),1.) else
            f"{_fmt_hours(hours)} valid calculated hourly values" if calculated else f"{_fmt_hours(hours)} valid hourly values"
        )
        if isinstance(v.index,pd.DatetimeIndex):
            from .period_display import format_timestamp, source_year
            multi=source_year(df) is None
            earlier=format_timestamp(low,multiple_years=multi,with_time=True)
            later=format_timestamp(high,multiple_years=multi,with_time=True)
            timing=(f" Lowest: {fmt(v.min())} {unit} on {earlier}; "
                    f"highest: {fmt(v.max())} {unit} on {later}.")
        else:
            timing=f" The observed range is {fmt(v.min())}–{fmt(v.max())} {unit}."
        quantiles=(f" P05 {fmt(v.quantile(.05))}, median {fmt(v.median())}, "
                   f"P95 {fmt(v.quantile(.95))} {unit}.")
        return (
            f"The {name} time series contains {coverage}, with a mean of "
            f"{fmt(v.mean())} {unit}."+timing+quantiles+" "+context
        )

    if kind in ("profile", "percentile", "time series / profile"):
        centre = profile_centre(fig,kind,label)
        plotted, x = _plotted_series(fig, centre)
        if plotted.empty:
            plotted, x = _plotted_series(fig)
        if localized:
            from .i18n import tr
            from .i18n.explorer import label as local_label
            if plotted.empty:return tr("finding.moisture.profile_empty",locale=locale,quantity=quantity)+" "+context
        if plotted.empty:
            return f"Selected {name} profile contains no numeric plotted ordinates. " + context
        if plotted.count()==1 and locale=="en":
            return f"The {centre} {name} for the selected period is {fmt(plotted.dropna().iloc[0])} {unit}. "+context
        smallest, largest = int(plotted.idxmin()), int(plotted.idxmax())
        at = lambda idx: format_plotted_time(x[idx], df, title=label) if idx < len(x) else f"plotted point {idx+1}"
        band_type = profile_band(fig,kind,label)
        band = ("P05–P95 shows the central 90% of observed values in each plotted period. "
                if band_type=="percentile" else
                "Min–max shows observed period extrema. " if band_type=="minmax" else "")
        if localized:
            band=tr("finding.moisture.band_percentile",locale=locale) if band_type=="percentile" else tr("finding.moisture.band_minmax",locale=locale) if band_type=="minmax" else ""
            text=tr("finding.moisture.profile",locale=locale,quantity=quantity,metric=local_label(centre.capitalize(),locale),low_at=when(at(smallest),locale),high_at=when(at(largest),locale),low=number(plotted.iloc[smallest],locale),high=number(plotted.iloc[largest],locale),unit=unit)
            return " ".join(x for x in (text,band,context) if x)
        return (
            f"In this selected {name} profile, the plotted {centre} is lowest at "
            f"{at(smallest)} ({fmt(plotted.iloc[smallest])} {unit}) and highest at "
            f"{at(largest)} ({fmt(plotted.iloc[largest])} {unit}). "
            + band + context
        )

    if kind in ("heatmap", "heat map"):
        traces = [tr for tr in getattr(fig, "data", ()) if getattr(tr, "type", "") == "heatmap"]
        if not traces:
            if localized:return msg("heatmap_empty")+" "+context
            return f"{name.capitalize()} heatmap is based on the selected cell statistic. " + context
        tr = traces[0]
        z = np.asarray(tr.z, dtype=float)
        if z.ndim != 2 or not np.isfinite(z).any():
            return msg("heatmap_empty") if localized else "No finite heatmap cells are displayed."
        lo = np.unravel_index(np.nanargmin(z), z.shape)
        hi = np.unravel_index(np.nanargmax(z), z.shape)
        from .period_display import format_heatmap_cell,english_calendar_date
        location = lambda p: format_heatmap_cell(fig, tr, p, df)
        if localized:return msg("heatmap",quantity=quantity,low=n(z[lo]),high=n(z[hi]),unit=unit,low_at=when(location(lo),locale),high_at=when(location(hi),locale))+" "+context
        return (
            f"Selected {name} cell statistic ranges from {fmt(z[lo])} {unit} "
            f"({english_calendar_date(location(lo))}) to {fmt(z[hi])} {unit} ({english_calendar_date(location(hi))}). "
            "The minimum and maximum identify the periods with the lowest and highest cell values. " + context
        )

    if kind in ("duration", "duration curve"):
        if localized:return msg("duration",quantity=quantity,hours=local_hours(hours,locale),unit=unit,**quantiles())+" "+context
        return (
            f"The {name} duration curve sorts valid values representing {_fmt_hours(hours)} h and shows their distribution. "
            f"P05 {fmt(v.quantile(.05))}, median {fmt(v.median())}, "
            f"P95 {fmt(v.quantile(.95))} {unit}. " + context
        )

    if kind in ("histogram", "box", "violin", "monthly boxplot", "monthly violin plot"):
        if localized:
            text=msg("distribution",quantity=quantity,unit=unit,**quantiles())
            if kind in ("box","violin","monthly boxplot","monthly violin plot") and isinstance(v.index,pd.DatetimeIndex):
                monthly=v.groupby(v.index.month).median()
                if not monthly.empty:text+=" "+msg("monthly_medians",high_month=translate(f"calendar.month_{int(monthly.idxmax())}_long",locale=locale),low_month=translate(f"calendar.month_{int(monthly.idxmin())}_long",locale=locale))
            return text+" "+context
        sentence = (
            f"{name.capitalize()} P05–P95 interval is "
            f"{fmt(v.quantile(.05))}–{fmt(v.quantile(.95))} {unit}; "
            f"median {fmt(v.median())} {unit}. "
        )
        if kind in ("box", "violin", "monthly boxplot", "monthly violin plot") and isinstance(v.index, pd.DatetimeIndex):
            monthly = v.groupby(v.index.month).median()
            if not monthly.empty:
                sentence += (
                    f"Highest monthly median occurs in {calendar.month_name[int(monthly.idxmax())]}; "
                    f"lowest in {calendar.month_name[int(monthly.idxmin())]}. "
                )
        return sentence + context

    if kind in ("diurnal", "typical daily profile"):
        if not isinstance(v.index, pd.DatetimeIndex):
            return "The selected diurnal profile needs an hourly time basis."
        centre = "median" if "median" in caption else "mean"
        grouped = v.groupby([v.index.month, v.index.hour])
        m = grouped.median() if centre == "median" else grouped.mean()
        if m.empty:
            return "No month–hour data are available."
        a, b = m.idxmin(), m.idxmax()
        return (
            f"The month–hour {centre} is lowest in month {a[0]} at {a[1]:02d}:00 "
            f"({fmt(m.min())} {unit}) and highest in month {b[0]} at {b[1]:02d}:00 "
            f"({fmt(m.max())} {unit}). " + context
        )

    if kind == "occurrence":
        basis = str(args[0]) if args else (
            "Days" if "days" in caption else "Percentage" if "percentage" in caption else "Hours")
        statistic = str(args[1]) if len(args) > 1 else "Mean"
        counts = []
        for tr in getattr(fig, "data", ()):
            raw = getattr(tr, "y", None)
            if raw is None:
                continue
            vals = pd.to_numeric(pd.Series(np.asarray(raw, dtype=object)), errors="coerce").dropna()
            if len(vals):
                amount = float(vals.mean() if basis.lower() == "percentage" else vals.sum())
                counts.append((amount, str(getattr(tr, "name", "") or "unlabelled")))
        dominant = max(counts, key=lambda pair: pair[0])[1] if counts else "not determined"
        detail = (
            f"Complete-day {statistic.lower()} values are classified."
            if basis.lower() == "days" else
            "Class percentages use valid observations per displayed period."
            if basis.lower() == "percentage" else
            "Classes represent disjoint observation-hour frequencies."
        )
        if column == W:
            from .extended_visualization import W_OCCURRENCE_EDGES, W_OCCURRENCE_NOTE
            meta=fig.layout.meta if isinstance(fig.layout.meta,dict) else {}
            if basis.lower()=="days":
                if statistic.lower()=="maximum":
                    detail+=" Daily maxima identify peak outdoor water-vapour content and potential peak ventilation moisture-removal requirements."
                elif statistic.lower()=="minimum":
                    detail+=" Daily minima identify persistent outdoor moisture exposure when even the lowest daily humidity ratio remains high."
                else:
                    detail+=" Daily means characterize the typical humidity ratio over each complete day."
            if tuple(meta.get("occurrence_edges",()))==W_OCCURRENCE_EDGES:
                detail+=" "+W_OCCURRENCE_NOTE
        if column == RH:
            from .extended_visualization import RH_OCCURRENCE_EDGES, RH_OCCURRENCE_NOTE
            meta=fig.layout.meta if isinstance(fig.layout.meta,dict) else {}
            if basis.lower()=="days":
                if statistic.lower()=="maximum":
                    detail+=" Daily maxima identify peak relative humidity, including short periods approaching saturation."
                elif statistic.lower()=="minimum":
                    detail+=" Daily minima identify persistent high humidity when even the driest observed interval remains humid."
                else:
                    detail+=" Daily means characterize the typical relative humidity over each complete day."
            if tuple(meta.get("occurrence_edges",()))==RH_OCCURRENCE_EDGES:
                detail+=" "+RH_OCCURRENCE_NOTE
        if column == DP:
            from .extended_visualization import DEW_POINT_OCCURRENCE_EDGES, DEW_POINT_OCCURRENCE_NOTE
            meta=fig.layout.meta if isinstance(fig.layout.meta,dict) else {}
            edges=tuple(meta.get("occurrence_edges",()))
            if basis.lower()=="days":
                if statistic.lower()=="maximum":
                    detail+=" Daily maxima describe peak moisture exposure; each day in a high class reaches its lower boundary at least once."
                elif statistic.lower()=="minimum":
                    detail+=" Daily minima describe persistent moisture exposure; each day in a high class stays at or above its lower boundary throughout its observed intervals."
                else:
                    detail+=" Daily means characterize the typical dew-point level over each complete day."
            if edges==DEW_POINT_OCCURRENCE_EDGES:
                detail+=" "+DEW_POINT_OCCURRENCE_NOTE
        return f"Most frequent displayed {name} class: {dominant}. {detail} " + context

    if localized:
        return translate_message("finding.humidity.selected",locale=locale,quantity=quantity,mean=n(v.mean()),low=n(v.min()),high=n(v.max()),unit=unit)+" "+context
    return (
        f"Selected {name}: mean {fmt(v.mean())} {unit}, "
        f"range {fmt(v.min())}–{fmt(v.max())} {unit}. " + context
    )
