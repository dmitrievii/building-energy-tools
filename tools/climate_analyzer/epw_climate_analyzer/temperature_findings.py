"""Figure-specific, source/plot-bound temperature interpretation (R2.1).

This module does not estimate indoor comfort, energy demand, HVAC capacity, or
night-ventilation performance from outdoor temperature alone.
"""
from __future__ import annotations

import calendar
from .i18n import tr as translate
import numpy as np
import pandas as pd
from .interpretations import _fmt, _fmt_hours, _duration_hours_from_count
from .period_display import format_plotted_time, format_heatmap_cell
from .profile_interpretation import canonical_profile_kind, profile_band, profile_centre


def _temperature_plot_series(fig, name=None):
    """Finite ordinates actually plotted; omit reference-quantile overlays."""
    for trace in getattr(fig, "data", ()):
        trace_name = str(getattr(trace, "name", "") or "")
        if name is not None and name.lower() not in trace_name.lower():
            continue
        if name is None and ("quantiles" in trace_name.lower() or "threshold" in trace_name.lower()):
            continue
        raw_y = getattr(trace, "y", None)
        values = np.asarray(() if raw_y is None else raw_y, dtype=object)
        if values.ndim != 1 or not len(values):
            continue
        numeric = pd.to_numeric(pd.Series(values), errors="coerce")
        if numeric.notna().any():
            raw_x = getattr(trace, "x", None)
            xs = list(() if raw_x is None else raw_x)
            return numeric, xs
    return pd.Series(dtype=float), []


def temperature_figure_interpretation(df, fig, kind, *, column="dry_bulb_temperature_c", title="", thresholds=(18., 26.), locale="en"):
    """Interpret the *selected figure*, not an unrelated annual summary.

    Plot values reflect actual figure aggregations; source counts reflect valid
    records in the active selection. Temperature thresholds are outdoor screens.
    """
    from .i18n.scientific import message,number,hours as local_hours,threshold,when
    from .i18n.explorer import label as local_label
    def msg(key, **values):return message("finding.temperature."+key,locale,**values)
    def n(value):return number(value,locale)
    data = pd.to_numeric(df.get(column, pd.Series(dtype=float)), errors="coerce").dropna()
    if data.empty:
        return msg("no_data") if locale!="en" else "No valid temperature observations support the selected figure."
    name = title or getattr(getattr(getattr(fig, "layout", None), "title", None), "text", "") or ""
    lower_name = name.lower()
    kind = canonical_profile_kind(kind,name)
    hours = _duration_hours_from_count(df, len(data))
    total = f"{_fmt_hours(hours)} observed hours"
    if column == "dry_bulb_temperature_c":
        low, high = map(float, thresholds)
        h_low = _duration_hours_from_count(df, int(data.lt(low).sum()))
        h_high = _duration_hours_from_count(df, int(data.gt(high).sum()))
        climate = (f"Outdoor exposure: {_fmt_hours(h_low)} h below {low:g} °C and "
                   f"{_fmt_hours(h_high)} h above {high:g} °C. "
                   "These outdoor-temperature frequencies indicate seasonal envelope and passive-control priorities.")
    else:
        climate = "Use this temperature series to identify seasonal exposure, extremes and opportunities for envelope design."

    if locale!="en":
        climate=(msg("exposure",low_hours=local_hours(h_low,locale),high_hours=local_hours(h_high,locale),low=threshold(low,locale),high=threshold(high,locale)) if column=="dry_bulb_temperature_c" else msg("envelope"))

    if kind in ("time_series", "native") or (kind == "time series / profile" and "observed values" in lower_name):
        if locale!="en":return msg("native",hours=local_hours(hours,locale),low=n(data.min()),high=n(data.max()),mean=n(data.mean()))+" "+climate
        return (f"Observed temperatures over {total} range from {_fmt(data.min())} to "
                f"{_fmt(data.max())} °C (mean {_fmt(data.mean())} °C). " + climate)

    if kind in ("profile", "percentile", "time series / profile"):
        metric = profile_centre(fig,kind,name).capitalize()
        series, x = _temperature_plot_series(fig, metric)
        if series.empty:
            series, x = _temperature_plot_series(fig)
        if series.empty:
            return (msg("profile_empty")+" " if locale!="en" else "Selected temperature profile reflects only valid observations. ") + climate
        if series.count()==1 and locale=="en":
            return f"The {metric.lower()} temperature for the selected period is {_fmt(series.dropna().iloc[0])} °C. "+climate
        lo, hi = int(series.idxmin()), int(series.idxmax())
        at = lambda idx: format_plotted_time(x[idx], df, title=name) if idx < len(x) else f"point {idx+1}"
        band_type = profile_band(fig,kind,name)
        envelope = ("The P05–P95 band shows the central 90% of observed temperatures for each plotted period. "
                    if band_type=="percentile" else
                    "The minimum and maximum show the extremes within each plotted period. "
                    if band_type=="minmax" else "")
        if locale!="en":
            band=msg("band_percentile") if band_type=="percentile" else msg("band_minmax") if band_type=="minmax" else ""
            return " ".join(x for x in (msg("profile",metric=local_label(metric,locale),low_at=when(at(lo),locale),high_at=when(at(hi),locale),low=n(series.iloc[lo]),high=n(series.iloc[hi])),band,climate) if x)
        import calendar
        months = {abbr: full for abbr, full in zip(calendar.month_abbr, calendar.month_name) if abbr}
        def position(idx):
            value = at(idx)
            return "in " + months.get(value, value) if value in months or value in months.values() else "at " + value
        return (f"In this selected profile, the plotted {metric.lower()} is lowest "
                f"{position(lo)} ({_fmt(series.iloc[lo])} °C) and highest "
                f"{position(hi)} ({_fmt(series.iloc[hi])} °C). {envelope}" + climate)

    if kind in ("heatmap", "heat map"):
        traces = [t for t in getattr(fig, "data", ()) if getattr(t, "type", "") == "heatmap"]
        if not traces:
            return (msg("heatmap_statistic")+" " if locale!="en" else "Temperature heatmap represents the selected cell statistic. ") + climate
        trace = traces[0]
        z = np.asarray(trace.z, dtype=float)
        if z.ndim != 2 or not np.isfinite(z).any():
            return msg("heatmap_empty") if locale!="en" else "No valid temperature cells are plotted."
        lo, hi = np.unravel_index(np.nanargmin(z), z.shape), np.unravel_index(np.nanargmax(z), z.shape)
        cell = lambda pos: format_heatmap_cell(fig, trace, pos, df)
        if locale!="en":return msg("heatmap",low=n(z[lo]),high=n(z[hi]),low_at=when(cell(lo),locale),high_at=when(cell(hi),locale))+" "+climate
        return (f"For the selected heatmap statistic, the lowest displayed cell is "
                f"{_fmt(z[lo])} °C ({cell(lo)}) and the highest is {_fmt(z[hi])} °C ({cell(hi)}). "
                "The absolute colour scale reveals the timing and seasonal concentration of outdoor temperatures. " + climate)

    if kind in ("duration", "duration curve"):
        if locale!="en":return msg("duration",hours=local_hours(hours,locale),p05=n(data.quantile(.05)),median=n(data.median()),p95=n(data.quantile(.95)))+" "+climate
        return (f"The temperature duration curve sorts valid temperatures representing {_fmt_hours(hours)} h and shows their distribution. "
                f"P05 = {_fmt(data.quantile(.05))} °C, median = {_fmt(data.median())} °C, "
                f"P95 = {_fmt(data.quantile(.95))} °C. " + climate)

    if kind in ("histogram", "box", "violin", "monthly boxplot", "monthly violin plot"):
        if locale!="en":
            parts=[msg("distribution",p05=n(data.quantile(.05)),p95=n(data.quantile(.95)),median=n(data.median()))]
            if kind in ("box","violin","monthly boxplot","monthly violin plot") and isinstance(data.index,pd.DatetimeIndex):
                monthly=data.groupby(data.index.month).median()
                if not monthly.empty:parts.append(msg("monthly_medians",high_month=translate(f"calendar.month_{int(monthly.idxmax())}_long",locale=locale),low_month=translate(f"calendar.month_{int(monthly.idxmin())}_long",locale=locale),high=n(monthly.max()),low=n(monthly.min())))
            parts.append(msg("distribution_context"))
            return " ".join(parts)
        base = (f"The observed distribution spans {_fmt(data.quantile(.05))}–"
                f"{_fmt(data.quantile(.95))} °C from P05 to P95; median {_fmt(data.median())} °C. ")
        if kind in ("box", "violin", "monthly boxplot", "monthly violin plot") and isinstance(data.index, pd.DatetimeIndex):
            monthly = data.groupby(data.index.month).median()
            if not monthly.empty:
                base += (f"Highest monthly median: {calendar.month_name[int(monthly.idxmax())]} "
                         f"({_fmt(monthly.max())} °C); lowest: {calendar.month_name[int(monthly.idxmin())]} "
                         f"({_fmt(monthly.min())} °C). ")
        return base + "The spread and monthly medians reveal how often envelope heating and summer overheating conditions occur."

    if kind in ("diurnal", "typical daily profile"):
        if not isinstance(data.index, pd.DatetimeIndex):
            return "The plotted daily profile describes outdoor clock-hour variability."
        statistic = "median" if "median" in lower_name else "mean"
        pooled = data.groupby([data.index.month, data.index.hour])
        series = pooled.median() if statistic == "median" else pooled.mean()
        if series.empty:
            return "No selected month-hour profiles are available."
        low_at, high_at = series.idxmin(), series.idxmax()
        return (f"Pooled month–hour {statistic} reaches {_fmt(series.min())} °C "
                f"(month {low_at[0]}, {low_at[1]:02d}:00) and {_fmt(series.max())} °C "
                f"(month {high_at[0]}, {high_at[1]:02d}:00). "
                "The day–night contrast identifies periods for evaluating thermal storage and night ventilation alongside humidity and wind.")

    if kind == "amplitude":
        series, x = _temperature_plot_series(fig)
        if series.empty:
            return "Amplitude is the difference between the observed maximum and minimum in each plotted aggregation period."
        max_at = int(series.idxmax())
        label = format_plotted_time(x[max_at], df, title=name) if max_at < len(x) else "selected period"
        scale = ("daily" if "daily" in lower_name else "weekly" if "weekly" in lower_name else
                 "monthly" if "monthly" in lower_name else "seasonal" if "seasonal" in lower_name else
                 "annual" if "annual" in lower_name else "selected-period")
        return (f"The mean plotted {scale} amplitude is {_fmt(series.mean())} K; "
                f"maximum {_fmt(series.max())} K at {label}. "
                "Amplitude is the within-period outdoor maximum minus minimum. "
                "Daily amplitudes describe diurnal swings; longer aggregation amplitudes describe seasonal or multi-day variability.")

    if kind == "occurrence":
        basis = "percentage" if "percentage" in lower_name else "days" if "days" in lower_name else "hours"
        if basis == "days":
            detail = "Each complete day is classified using its chosen daily statistic."
        elif basis == "percentage":
            detail = "Percentages use valid source observations as the denominator within each reported period."
        else:
            detail = "Classes count observed source intervals and are mutually exclusive."
        classes = []
        for trace in getattr(fig, "data", ()):
            ys = pd.to_numeric(pd.Series(list(getattr(trace, "y", ()))), errors="coerce").dropna()
            if not ys.empty:
                amount = float(ys.mean() if basis == "percentage" else ys.sum())
                classes.append((amount, str(getattr(trace, "name", "") or "unnamed class")))
        dominant = max(classes)[1] if classes else "n/a"
        return (f"The most frequent plotted temperature class is {dominant} "
                f"(based on {basis} for the selected periods). " + detail + " " + climate)

    if kind == "degree":
        values = []
        for trace in getattr(fig, "data", ()):
            nm = str(getattr(trace, "name", "") or "")
            ys = pd.to_numeric(pd.Series(list(getattr(trace, "y", ()))), errors="coerce").dropna()
            if not ys.empty:
                values.append((nm, float(ys.sum())))
        metric = "degree-hours" if "degree-hours" in lower_name else "degree-days"
        unit = "K·h" if metric == "degree-hours" else "K·d"
        result = ", ".join(f"{nm}: {_fmt(v)} {unit}" for nm, v in values)
        method = ("Source-interval temperature differences are integrated." if metric == "degree-hours"
                  else "Complete daily mean outdoor temperatures are evaluated before applying the base.")
        return f"{result}. {method} These climatic temperature sums help compare the relative duration and severity of heating and cooling exposure."

    if kind == "temp_threshold":
        counts = []
        for trace in getattr(fig, "data", ()):
            ys = pd.to_numeric(pd.Series(list(getattr(trace, "y", ()))), errors="coerce").dropna()
            if not ys.empty:
                counts.append(f'{str(getattr(trace, "name", "") or "Condition")}: {_fmt_hours(ys.sum())} h')
        return ("; ".join(counts) + ". " if counts else "") + "The selected thresholds quantify the duration of cold and warm outdoor conditions relevant to envelope and seasonal-control design."

    if kind == "day_indicators":
        return ("A frost day has a sampled daily minimum below 0 °C. A tropical night has a sampled daily minimum "
                "at or above 20 °C under the selected inclusive convention. Complete observed days supply both indicators, "
                "identifying seasonal frost exposure and sustained overnight warmth.")
    if kind == "temp_events":
        return ("An event requires at least three consecutive complete qualifying days. "
                "The selected daily maximum, mean or minimum criterion determines which consecutive days form each event.")
    return climate
