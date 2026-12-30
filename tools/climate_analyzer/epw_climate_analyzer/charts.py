"""Plotly chart factory functions for EPW climate analysis."""

from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.colors import sample_colorscale
import psychrolib
from .humidity_display import source_humidity_chart, humidity_ratio, current_water_curve, guide_temperature_range

from .aggregations import (
    HEATMAP_COMPARE_HOUR,
    aggregate_summary,
    aggregate_sum,
    duration_curve,
    monthly_box_data,
    native_interval_hours,
    temporal_heatmap_matrix,
    profile_has_multiple_observations, profile_groups, period_total_series,
)
from .temporal_filtering import CALENDAR_PROFILE, CHRONOLOGICAL, INTERANNUAL_OVERLAY, display_period_labels, is_multiyear, time_basis
from .interannual_profiles import interannual_minmax_figure, interannual_percentile_figure
from .psychrometrics import DEFAULT_PRESSURE_PA, psychrometric_rh_curves
from .psychrometric_distribution import add_climate_zone_traces, psychrometric_axis_ranges
from .chart_theme import (
    BINARY_SUITABILITY_COLORSCALE,
    TEMPERATURE_HEATMAP_COLUMNS,
    TEMPERATURE_COMFORT_COLORSCALE,
    temperature_gradient_domain,
    temperature_coloraxis,
    ILLUMINANCE_COLUMNS,
    POA_COMPONENT_COLORS,
    SOURCE_IRRADIATION_COLORS,
    SOURCE_IRRADIANCE_COLORS,
    SOLAR_COLORSCALE,
    is_irradiation_metric,
    CLIMATE_COLORS,
    PSYCHROMETRIC_TILE_COLORSCALE,
    DEFAULT_METRIC_COLOR,
    WIND_SPEED_COLOR_MAP,
    WIND_SPEED_LABELS,
    WIND_SPEED_COLUMNS,
    WIND_DIRECTION_COLUMNS,
    WIND_DIRECTION_TICKS,
    WIND_DIRECTION_LABELS,
    wind_speed_colorscale,
    metric_band_colors,
    metric_color,
    metric_colorscale,
    rgba,
    semantic_color_from_text,
)

psychrolib.SetUnitSystem(psychrolib.SI)


PLOT_TEMPLATE = "plotly_white"
MONTH_LABELS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]

BINARY_BLUE_COLORSCALE = [
    [0.00, "rgba(255,255,255,0.0)"],
    [0.01, "#eff6ff"],
    [1.00, "#1d4ed8"],
]
PRECIPITATION_COLORSCALE = [
    [0.00, "#ffffff"],
    [0.08, "#eff6ff"],
    [0.35, "#93c5fd"],
    [0.70, "#2563eb"],
    [1.00, "#172554"],
]
MONTH_COLORS = [
    "#2563eb", "#0ea5e9", "#14b8a6", "#22c55e", "#84cc16", "#eab308",
    "#f97316", "#ef4444", "#d946ef", "#8b5cf6", "#6366f1", "#475569",
]

PHYSICAL_BOUNDS: dict[str, tuple[float | None, float | None]] = {
    "relative_humidity_pct": (0.0, 100.0),
    "humidity_ratio_g_kg": (0.0, None),
    "specific_volume_m3_kg": (0.0, None),
    "moist_air_density_kg_m3": (0.0, None),
    "atmospheric_station_pressure_pa": (30000.0, 120000.0),
    "global_horizontal_radiation_wh_m2": (0.0, None),
    "direct_normal_radiation_wh_m2": (0.0, None),
    "diffuse_horizontal_radiation_wh_m2": (0.0, None),
    "global_horizontal_illuminance_lux": (0.0, None),
    "direct_normal_illuminance_lux": (0.0, None),
    "diffuse_horizontal_illuminance_lux": (0.0, None),
    "wind_speed_m_s": (0.0, None),
    "wind_direction_deg": (0.0, 360.0),
    "total_sky_cover_tenths": (0.0, 10.0),
    "opaque_sky_cover_tenths": (0.0, 10.0),
    "liquid_precipitation_depth_mm": (0.0, None),
    "snow_depth_cm": (0.0, None),
    "natural_ventilation_suitable": (0.0, 1.0),
    "night_flushing_suitable": (0.0, 1.0),
}


def _finite_min_max(values) -> tuple[float | None, float | None]:
    """Return finite minimum and maximum for a vector-like object."""
    arr = np.asarray(values, dtype=float).ravel()
    arr = arr[np.isfinite(arr)]
    if arr.size == 0:
        return None, None
    return float(np.nanmin(arr)), float(np.nanmax(arr))


def _axis_limits_for_column(column: str, values=None, pad_fraction: float = 0.05) -> tuple[float | None, float | None]:
    """Return readable axis limits constrained by physical bounds where known."""
    physical_min, physical_max = PHYSICAL_BOUNDS.get(column, (None, None))
    data_min, data_max = _finite_min_max(values) if values is not None else (None, None)
    if data_min is None or data_max is None:
        return physical_min, physical_max
    span = max(data_max - data_min, 1e-9)
    lo = data_min - span * pad_fraction
    hi = data_max + span * pad_fraction
    if physical_min is not None:
        lo = max(lo, physical_min)
    if physical_max is not None:
        hi = min(hi, physical_max)
    if abs(hi - lo) < 1e-9:
        hi = lo + 1.0
    return lo, hi


def _apply_axis_constraints(fig: go.Figure, column: str | None = None, x_values=None, y_values=None, y_column: str | None = None) -> go.Figure:
    """Apply initial ranges and allowed autorange limits without disabling zoom."""
    if y_column or column:
        lo, hi = _axis_limits_for_column(y_column or column or "", y_values)
        if lo is not None or hi is not None:
            fig.update_yaxes(range=[lo, hi], autorangeoptions=dict(minallowed=lo, maxallowed=hi))
    if x_values is not None:
        try:
            finite = pd.Series(x_values).dropna()
            if not finite.empty and not pd.api.types.is_string_dtype(finite):
                fig.update_xaxes(range=[finite.min(), finite.max()], autorangeoptions=dict(minallowed=finite.min(), maxallowed=finite.max()))
        except Exception:
            pass
    return fig


def _period_x(summary: pd.DataFrame, aggregation: str) -> list:
    """Return source-neutral period labels without collapsing chronological years."""
    return display_period_labels(summary.index, aggregation, time_basis(summary))


def _year_neutral_monthly(summary: pd.DataFrame, aggregation: str) -> bool:
    """Return whether a monthly result should use the legacy Jan...Dec axis order."""
    if aggregation != "Monthly":
        return False
    idx = summary.index
    return not (
        isinstance(idx, pd.DatetimeIndex)
        and time_basis(summary) == CHRONOLOGICAL
        and is_multiyear(idx)
    )


def _heatmap_colorscale(column: str, values=None, temperature_thresholds: tuple[float, float] | None = None):
    """Return a valid semantic colorscale for the selected climate variable."""
    if column in TEMPERATURE_HEATMAP_COLUMNS:
        vmin,vmax=_finite_min_max(values)
        return temperature_gradient_domain(vmin,vmax,temperature_thresholds or (18.,26.))[2]
    if column in {"natural_ventilation_suitable", "night_flushing_suitable"}:
        return metric_colorscale(column)
    if "suitable" in column:
        return BINARY_SUITABILITY_COLORSCALE
    if column in ("liquid_precipitation_depth_mm","snow_depth_cm",*WIND_SPEED_COLUMNS,*WIND_DIRECTION_COLUMNS):
        return metric_colorscale(column)
    if "sky_cover" in column:
        return [[0.0, "rgba(255,255,255,0.0)"], [0.25, "#dbeafe"], [1.0, "#0f172a"]]
    if "illuminance" in column:
        return metric_colorscale(column)
    if is_irradiation_metric(column):
        return SOLAR_COLORSCALE
    return metric_colorscale(column)


def apply_common_layout(fig: go.Figure, title: str, x_label: str, y_label: str) -> go.Figure:
    """Apply a consistent layout to all figures."""
    fig.update_layout(
        title=title,
        xaxis_title=x_label,
        yaxis_title=y_label,
        template=PLOT_TEMPLATE,
        hovermode="x unified",
        legend_title_text="Series",
        margin=dict(l=40, r=20, t=70, b=45),
    )
    return fig


def _format_profile_period(fig,df,aggregation):
    """Format source dates in plot ticks and hover without altering x data."""
    from .calendar_heatmap_axes import set_period_axis_scope,apply_monthly_axes
    from .period_display import format_plotted_time
    set_period_axis_scope(fig,df,aggregation=aggregation)
    reference=df.attrs.get("r237_reference_resolution") if aggregation=="Native" else None
    formats={"annual":"%Y","monthly":"%Y-%m","daily":"%Y-%m-%d"}
    if reference in formats:
        meta=dict(fig.layout.meta or {})
        meta["r237_native_reference_axis"]=reference
        fig.update_layout(meta=meta)
        for trace in fig.data:
            hover=str(trace.hovertemplate or "")
            token="%{x|"+formats[reference]+"}"
            trace.hovertemplate=hover.replace("%{x}",token) if "%{x}" in hover else token+"<br>"+hover
        return apply_monthly_axes(fig)
    if aggregation=="Daily":
        for trace in fig.data:
            xs=getattr(trace,"x",None)
            if xs is None or len(xs)==0 or getattr(trace,"customdata",None) is not None:
                continue
            labels=[format_plotted_time(v,df,aggregation="Daily") for v in xs]
            if any(label!=str(v) for label,v in zip(labels,xs)):
                trace.customdata=labels
                hover=str(trace.hovertemplate or "")
                if "%{x}" in hover:
                    trace.hovertemplate=hover.replace("%{x}","Date %{customdata}")
                else:
                    trace.hovertemplate="Date %{customdata}<br>"+hover
    elif aggregation in ("Hourly","Native"):
        from datetime import date, datetime
        for trace in fig.data:
            xs=getattr(trace,"x",None)
            if xs is None or len(xs)==0 or not isinstance(xs[0],(pd.Timestamp,np.datetime64,datetime,date)):
                continue
            hover=str(trace.hovertemplate or "")
            token="%{x|%Y-%m-%d %H:%M}" if reference in ("hourly","10min") else "%{x|%d.%m at %H:%M}"
            if "%{x}" in hover:
                trace.hovertemplate=hover.replace("%{x}",token)
            else:
                trace.hovertemplate=token+"<br>"+hover
    return apply_monthly_axes(fig)


def profile_line_chart(df,column,aggregation,title,unit,representation="Observed values"):
    """One trace for direct/summary values; year traces for overlay."""
    from .aggregations import _circular_mean_degrees
    if aggregation!="Native" and time_basis(df)==INTERANNUAL_OVERLAY:
        from .interannual_profiles import interannual_profile_figure
        kind={"Mean":"mean","Median":"median"}.get(representation,"yearly")
        return interannual_profile_figure(df,column,aggregation,title,unit,kind=kind)
    if aggregation=="Native":
        values=pd.to_numeric(df[column],errors="coerce").sort_index()
        x=values.index
    else:
        grouped=profile_groups(df,column,aggregation)
        if representation=="Total":
            values=period_total_series(pd.to_numeric(df[column],errors="coerce"),df,aggregation)
        elif representation=="Circular mean":
            values=grouped.apply(_circular_mean_degrees)
        elif representation=="Median":values=grouped.median()
        else:values=grouped.mean()
        if aggregation=="Seasonal" and time_basis(df)!=CALENDAR_PROFILE and not is_multiyear(df):
            from .temporal_filtering import SEASON_ORDER
            values=values.reindex(list(SEASON_ORDER))
        if time_basis(df)==CHRONOLOGICAL and aggregation=="Hourly":x=values.index
        else:x=display_period_labels(values.index,aggregation,time_basis(df))
    color=metric_band_colors(column)[1]
    fig=go.Figure(go.Scatter(x=x,y=values,mode="lines" if len(values)>48 else "lines+markers",
              name=representation,line=dict(color=color,width=1.8),connectgaps=False,
              hovertemplate="%{x}<br>%{y:.3g} "+unit+"<extra></extra>"))
    fig=apply_common_layout(fig,title,"Time" if aggregation in ("Hourly","Native") else "Month" if aggregation=="Monthly" else "Period",unit)
    if aggregation=="Monthly" and (time_basis(df)==CALENDAR_PROFILE or not is_multiyear(df)):
        fig.update_xaxes(categoryorder="array",categoryarray=MONTH_LABELS)
    _format_profile_period(fig,df,aggregation)
    # Totals can exceed per-record physical bounds; never clip their domain.
    if representation=="Total":return fig
    fig=_apply_axis_constraints(fig,column=column,y_values=values)
    finite=values.dropna()
    if len(finite)==1 and "temperature" in column:
        point=float(finite.iloc[0])
        pad=max(abs(point)*.05,.5)
        fig.update_traces(marker=dict(size=10))
        fig.update_yaxes(range=[point-pad,point+pad],autorangeoptions=dict(minallowed=point-pad,maxallowed=point+pad))
    return fig


def solar_profile_axis(fig, column, unit):
    """Deterministic, zero-based irradiation scale from plotted values only."""
    import math
    if not is_irradiation_metric(column) or unit not in ("Wh/m²", "kWh/m²", "W/m²", "Wh/m2", "kWh/m2", "W/m2"):
        return fig
    axis=fig.layout.yaxis
    if axis.type not in (None,"linear") or axis.matches or axis.scaleanchor:
        return fig
    maxima=[]
    for trace in fig.data:
        if trace.type not in ("scatter","scattergl","bar") or trace.yaxis not in (None,"y"):
            continue
        if trace.visible is False or trace.visible=="legendonly" or trace.y is None:
            continue
        values=pd.to_numeric(pd.Series(trace.y),errors="coerce").to_numpy(dtype=float)
        values=values[np.isfinite(values)]
        if values.size:
            if values.min()<0:
                return fig
            maxima.append(float(values.max()))
    if not maxima:
        return fig
    peak=max(maxima)
    target=peak*1.05/10 if peak>0 else .1
    decade=10.**math.floor(math.log10(target))
    step=next(m*decade for m in (1,2,2.5,5,10) if m*decade>=target)
    upper=math.ceil(peak*1.05/step)*step if peak>0 else 1.
    fig.update_yaxes(range=[0.,upper],autorange=False,tickmode="linear",
                     tick0=0.,dtick=step,autorangeoptions=dict(minallowed=0.,maxallowed=upper))
    return fig


def time_series_profile_chart(df,column,aggregation,title,unit,representation):
    if representation=="Min–mean–max":
        fig=profile_ribbon_chart(df,column,aggregation,title,unit)
    elif representation=="P05–median–P95":
        fig=percentile_band_chart(df,column,aggregation,title,unit)
    else:
        fig=profile_line_chart(df,column,aggregation,title,unit,representation)
    return solar_profile_axis(fig,column,fig.layout.yaxis.title.text or unit)


def profile_ribbon_chart(
    df: pd.DataFrame,
    column: str,
    aggregation: str,
    title: str,
    unit: str,
    extensive: bool = False,
) -> go.Figure:
    """Create an hourly line or aggregated min/mean/max ribbon chart.

    The aggregated mode exposes minimum, central and maximum values at the
    same x-position through Plotly's unified hover. This makes the ribbon useful
    for copying exact min/mean/max values without searching separate points.
    """
    if not extensive and aggregation=="Hourly" and not profile_has_multiple_observations(df,column,aggregation):
        return profile_line_chart(df,column,aggregation,title,unit)
    if time_basis(df) == INTERANNUAL_OVERLAY:
        return interannual_minmax_figure(df, column, aggregation, title, unit)

    if extensive:
        summary = aggregate_sum(df, column, aggregation)
        central = "sum" if aggregation != "Hourly" else "mean"
    else:
        summary = aggregate_summary(df, column, aggregation)
        central = "mean"

    low_color, central_color, high_color, band_fill = metric_band_colors(column)
    fig = go.Figure()
    if extensive and aggregation == "Hourly" and time_basis(summary) == CHRONOLOGICAL:
        x = summary.index
        fig.add_trace(
            go.Scatter(
                x=x,
                y=summary[central],
                mode="lines",
                name=f"Hourly {unit}",
                line=dict(color=central_color, width=1.6),
                hovertemplate="%{x}<br>Value: %{y:.2f} " + unit + "<extra></extra>",
            )
        )
        fig = apply_common_layout(fig, title, "Time", unit)
        _format_profile_period(fig,df,aggregation)
        return _apply_axis_constraints(fig, column=column, x_values=x, y_values=summary[central])

    x = _period_x(summary, aggregation)
    fig.add_trace(
        go.Scatter(
            x=x,
            y=summary["max"],
            mode="lines+markers",
            name="Maximum",
            line=dict(color=high_color, width=1.4),
            hovertemplate="Maximum: %{y:.2f} " + unit + "<extra></extra>",
        )
    )
    fig.add_trace(
        go.Scatter(
            x=x,
            y=summary["min"],
            mode="lines+markers",
            name="Minimum",
            line=dict(color=low_color, width=1.4),
            fill="tonexty",
            fillcolor=band_fill,
            hovertemplate="Minimum: %{y:.2f} " + unit + "<extra></extra>",
        )
    )
    fig.add_trace(
        go.Scatter(
            x=x,
            y=summary[central],
            mode="lines+markers",
            name="Mean" if central == "mean" else "Sum",
            line=dict(color=central_color, width=2.2),
            hovertemplate=("Mean: %{y:.2f} " + unit + "<extra></extra>") if central == "mean" else ("Sum: %{y:.2f} " + unit + "<extra></extra>"),
        )
    )
    fig = apply_common_layout(fig, title, "Month" if aggregation=="Monthly" else "Period", unit)
    if _year_neutral_monthly(summary, aggregation):
        fig.update_xaxes(categoryorder="array", categoryarray=MONTH_LABELS)
    _format_profile_period(fig,df,aggregation)
    return _apply_axis_constraints(fig, column=column, y_values=pd.concat([summary["min"], summary[central], summary["max"]]))

def percentile_band_chart(df: pd.DataFrame, column: str, aggregation: str, title: str, unit: str) -> go.Figure:
    """Create a percentile-band chart using P05, median and P95."""
    if aggregation=="Hourly" and not profile_has_multiple_observations(df,column,aggregation):
        return profile_line_chart(df,column,aggregation,title,unit)
    if time_basis(df) == INTERANNUAL_OVERLAY:
        return interannual_percentile_figure(df, column, aggregation, title, unit)
    summary = aggregate_summary(df, column, aggregation)
    x = _period_x(summary, aggregation)
    low_color, central_color, high_color, band_fill = metric_band_colors(column)
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=x, y=summary["p95"], mode="lines+markers", name="Upper 5% boundary (P95)", line=dict(color=high_color, width=1.4), hovertemplate="Upper 5% boundary (P95): %{y:.2f} " + unit + "<extra></extra>"))
    fig.add_trace(
        go.Scatter(
            x=x,
            y=summary["p05"],
            mode="lines+markers",
            name="Lower 5% boundary (P05)",
            line=dict(color=low_color, width=1.4),
            fill="tonexty",
            fillcolor=band_fill,
            hovertemplate="Lower 5% boundary (P05): %{y:.2f} " + unit + "<extra></extra>",
        )
    )
    fig.add_trace(go.Scatter(x=x, y=summary["median"], mode="lines+markers", name="Median", line=dict(color=central_color, width=2.2), hovertemplate="Median: %{y:.2f} " + unit + "<extra></extra>"))
    fig = apply_common_layout(fig, title, "Month" if aggregation=="Monthly" else "Period", unit)
    if _year_neutral_monthly(summary, aggregation):
        fig.update_xaxes(categoryorder="array", categoryarray=MONTH_LABELS)
    _format_profile_period(fig,df,aggregation)
    return _apply_axis_constraints(fig, column=column, y_values=pd.concat([summary["p05"], summary["median"], summary["p95"]]))

def temporal_heatmap_chart(
    df: pd.DataFrame,
    column: str,
    row_group: str,
    compare_across: str,
    statistic: str,
    title: str,
    unit: str,
    temperature_thresholds: tuple[float, float] | None = None,
    *,
    matrix_override: pd.DataFrame | None = None,
) -> go.Figure:
    """Create a period × comparison-dimension heatmap with an explicit cell statistic."""
    matrix = matrix_override if matrix_override is not None else temporal_heatmap_matrix(
        df,
        column,
        row_group=row_group,
        compare_across=compare_across,
        statistic=statistic,
    )
    if matrix.empty:
        raise ValueError("No numeric observations remain for the selected heat-map configuration.")

    period_label = str(row_group).strip().capitalize()
    zmin, zmax = _axis_limits_for_column(column, matrix.values, pad_fraction=0.0)
    if column in TEMPERATURE_HEATMAP_COLUMNS:
        # One absolute colour domain for the three psychrometric temperatures
        # within this selected data scope, independent of the cell statistic.
        temperature_thresholds=temperature_thresholds or (18.,26.)
        temperature_axis=temperature_coloraxis(frames=(df,),values=(matrix.values,),thresholds=temperature_thresholds)
        zmin,zmax,colorscale=temperature_axis["cmin"],temperature_axis["cmax"],temperature_axis["colorscale"]
    else:colorscale = _heatmap_colorscale(column, matrix.values, temperature_thresholds)
    if column == "relative_humidity_pct":
        # Fixed physical domain, independent of climate, period and statistic.
        zmin,zmax=0.,100.
    if column == "humidity_ratio_g_kg":
        # Absolute moisture content has no universal finite upper bound.
        # Use the selected source scope, not the reduced cell extrema, so
        # switching aggregation/statistic does not change the colour meaning.
        _,source_max=_finite_min_max(pd.to_numeric(df[column],errors="coerce"))
        _,cell_max=_finite_min_max(matrix.values)
        upper=max(0.,source_max or 0.,cell_max or 0.)
        zmin,zmax=0.,max(5.,float(np.ceil(upper/5.)*5.))
    if column == "moist_air_enthalpy_kj_kg":
        # Enthalpy is reference-dependent and may be negative. Keep its
        # signed source-scope domain independent of reductions of the data.
        lo,hi=_finite_min_max(pd.to_numeric(df[column],errors="coerce"))
        if lo is not None and hi is not None:
            zmin=float(np.floor(lo/10.)*10.)
            zmax=float(np.ceil(hi/10.)*10.)
            if zmin==zmax:zmax=zmin+10.
    if column in ("specific_volume_m3_kg","moist_air_density_kg_m3"):
        # Use the full selected source range rather than the reduced cell
        # extrema. Zero is not a useful display anchor for atmospheric air.
        lo,hi=_finite_min_max(pd.to_numeric(df[column],errors="coerce"))
        if lo is not None and hi is not None:
            zmin=max(0.,float(np.floor(lo*100.+1e-9)/100.))
            zmax=float(np.ceil(hi*100.-1e-9)/100.)
            if zmax<=zmin:zmax=zmin+.01
    if column == "atmospheric_station_pressure_pa":
        # Station pressure depends on elevation; keep the selected source
        # domain rather than a sea-level reference or a zero-based scale.
        lo,hi=_finite_min_max(pd.to_numeric(df[column],errors="coerce"))
        if lo is not None and hi is not None:
            zmin=float(np.floor(lo/100.)*100.)
            zmax=float(np.ceil(hi/100.)*100.)
            if zmax<=zmin:zmax=zmin+100.
    if column == "liquid_precipitation_depth_mm":
        # A dry interval is a meaningful precipitation state.
        zmin = 0.0
    if is_irradiation_metric(column):
        # Zero irradiation is white even for a daytime-only filter. Preserve
        # all numeric cell values; do not truncate any signed derived quantity.
        lo,hi=_finite_min_max(matrix.values)
        if lo is not None and lo>=0.:
            zmin,zmax=0.,max(1e-9,hi or 0.) if hi else (100. if column.endswith("_pct") else 1.)
    radiation_family=next((group for group in (POA_COMPONENT_COLORS,SOURCE_IRRADIATION_COLORS,SOURCE_IRRADIANCE_COLORS) if column in group),None)
    if radiation_family is not None:
        # Compare equivalent components in the same selected source scope,
        # never mix W/m² and Wh/m². Totals need matching cell aggregates.
        maxima=[]
        for c in radiation_family:
            if c not in df:continue
            other=(matrix.values if c==column else temporal_heatmap_matrix(df,c,row_group,compare_across,statistic).values) if statistic=="Total" else pd.to_numeric(df[c],errors="coerce")
            _,hi=_finite_min_max(other)
            if hi is not None:maxima.append(hi)
        _,hi=_finite_min_max(matrix.values)
        zmin,zmax=0.,max([1.,hi or 0.,*maxima])
    if column in ILLUMINANCE_COLUMNS:
        # A common absolute domain makes equal lux values equal colours
        # across all illuminance components in the selected source scope.
        maxima=[_finite_min_max(pd.to_numeric(df[c],errors="coerce"))[1] for c in ILLUMINANCE_COLUMNS if c in df]
        _,cell_max=_finite_min_max(matrix.values)
        zmin,zmax=0.,max(1000.,float(np.ceil(max([0.,cell_max or 0.]+[v for v in maxima if v is not None])/1000.)*1000.))
    if column in WIND_DIRECTION_COLUMNS:
        # Do not rescale to the observed range: 0 and 360 are the same
        # direction, even when the selected scope occupies one quadrant.
        zmin,zmax=0.,360.
    if column in WIND_SPEED_COLUMNS:
        # The same physical speed keeps the same colour across speed/gust
        # and temporal reductions; the upper endpoint never clips data.
        maxima=[_finite_min_max(pd.to_numeric(df[c],errors="coerce"))[1] for c in WIND_SPEED_COLUMNS if c in df]
        _,cell_max=_finite_min_max(matrix.values)
        upper=max([12.,cell_max or 0.,*[v for v in maxima if v is not None]])
        zmin,zmax=0.,float(np.ceil(upper/2.)*2.)
        colorscale=wind_speed_colorscale(zmax)
    if column == "snow_depth_cm":
        # Zero snow is white. Keep the same display domain over the selected
        # source scope, with a nondegenerate range even in snow-free climates.
        _,source_max=_finite_min_max(pd.to_numeric(df[column],errors="coerce"))
        _,cell_max=_finite_min_max(matrix.values)
        zmin,zmax=0.,max(5.,float(np.ceil(max(0.,source_max or 0.,cell_max or 0.)/5.)*5.))
    fig = px.imshow(
        matrix,
        aspect="auto",
        color_continuous_scale=colorscale,
        zmin=zmin,
        zmax=zmax,
        labels=dict(x=period_label, y=compare_across, color=unit),
        title=title,
    )
    if str(row_group).strip().lower() == "month" and all(isinstance(value, (int, np.integer)) for value in matrix.columns):
        fig.update_xaxes(tickmode="array", tickvals=list(range(1, 13)), ticktext=MONTH_LABELS)
    if compare_across == "Year":
        years = [int(value) for value in matrix.index]
        fig.update_yaxes(tickmode="array", tickvals=years, ticktext=[str(year) for year in years])
    fig.update_layout(template=PLOT_TEMPLATE, margin=dict(l=40, r=20, t=70, b=45))
    from .calendar_heatmap_axes import apply_calendar_heatmap_axes
    from .calendar_heatmap_axes import set_period_axis_scope
    if column in TEMPERATURE_HEATMAP_COLUMNS:
        fig.update_coloraxes(**temperature_axis)
    if column in WIND_DIRECTION_COLUMNS:
        fig.update_coloraxes(colorbar=dict(title="Direction [°]",
            tickmode="array",tickvals=list(WIND_DIRECTION_TICKS),
            ticktext=[f"{label} · {angle}°" for angle,label in zip(WIND_DIRECTION_TICKS,WIND_DIRECTION_LABELS)]))
    if column=="snow_depth_cm" or column in WIND_SPEED_COLUMNS or column in WIND_DIRECTION_COLUMNS:
        fig.update_layout(plot_bgcolor="#F1F3F5")
        fig.update_xaxes(showgrid=False)
        fig.update_yaxes(showgrid=False)
    # Physical quantity semantics accompany the canonical heatmap for all renderers.
    categorical=(column in WIND_DIRECTION_COLUMNS or "suitable" in column or column in ("nv","snow_cover","atlas_suitable"))
    fig.data[0].meta={"heatmap_quantity":column,"heatmap_semantics":"categorical" if categorical else "continuous"}
    set_period_axis_scope(fig,df)
    return apply_calendar_heatmap_axes(fig,period=row_group)


def heatmap_chart(
    df: pd.DataFrame,
    column: str,
    row_group: str,
    title: str,
    unit: str,
    temperature_thresholds: tuple[float, float] | None = None,
) -> go.Figure:
    """Create the legacy period-by-hour heatmap using mean cell values."""
    return temporal_heatmap_chart(
        df,
        column,
        row_group=row_group,
        compare_across=HEATMAP_COMPARE_HOUR,
        statistic="Mean",
        title=title,
        unit=unit,
        temperature_thresholds=temperature_thresholds,
    )


def month_hour_heatmap(
    df: pd.DataFrame,
    column: str,
    title: str,
    unit: str,
    aggfunc: str = "mean",
    temperature_thresholds: tuple[float, float] | None = None,
) -> go.Figure:
    """Create the legacy month-by-hour heatmap through the generic heatmap engine."""
    statistic = {
        "mean": "Mean",
        "min": "Minimum",
        "max": "Maximum",
        "median": "Median",
        "sum": "Total",
    }.get(str(aggfunc).strip().lower())
    if statistic is None:
        raise ValueError(f"Unsupported month-hour aggregation: {aggfunc}")
    return temporal_heatmap_chart(
        df,
        column,
        row_group="month",
        compare_across=HEATMAP_COMPARE_HOUR,
        statistic=statistic,
        title=title,
        unit=unit,
        temperature_thresholds=temperature_thresholds,
    )


def duration_chart(df: pd.DataFrame, column: str, title: str, unit: str, ascending: bool = False) -> go.Figure:
    """Create a sorted duration curve on a physical-hours axis."""
    values = duration_curve(df, column, ascending=ascending)
    from .duration_compression import vertices,mark_trace
    drawn,contract=vertices(values,column,"duration_hours")
    fig = px.line(drawn, x="duration_hours", y=column, title=title, labels={"duration_hours": "Sorted duration [h]", column: unit})
    if contract:mark_trace(fig.data[0],drawn,contract)
    fig.update_traces(line_color=metric_color(column), hovertemplate="Sorted duration: %{x:.2f} h<br>Value: %{y:.2f} " + unit + "<extra></extra>")
    fig.update_layout(template=PLOT_TEMPLATE, margin=dict(l=40, r=20, t=70, b=45))
    fig = _apply_axis_constraints(fig, column=column, y_values=values[column])
    if not values.empty:
        endpoint=float(values["duration_hours"].iloc[-1])
        if endpoint>0:
            from .duration_axes import apply_duration_axis
            apply_duration_axis(fig,endpoint)
    return fig

def histogram_chart(df: pd.DataFrame, column: str, title: str, unit: str, bins: int = 40, *, record_counts: bool = False) -> go.Figure:
    """Histogram weighted by proven duration, or explicitly by record count."""
    from . import longterm_chart_kernels as kernels
    if kernels.compact_admitted(df,column):
        axis_label="Number of observations" if record_counts else "Hours"
        weight=1. if record_counts else native_interval_hours(df)
        summary=kernels.histogram(df,column,bins,weight)
        fig=go.Figure(go.Bar(x=summary.center.to_numpy(),y=summary.weight.to_numpy(),
            width=(summary.right-summary.left).to_numpy(),marker_color=metric_color(column),
            customdata=summary[["left","right","count"]].to_numpy(),
            meta={"r245a_reduction":"histogram","weight_unit":axis_label},
            hovertemplate="[%{customdata[0]:.3g}, %{customdata[1]:.3g}]<br>%{y:.3g}<extra></extra>"))
        fig.update_layout(title=title,xaxis_title=unit,template=PLOT_TEMPLATE,yaxis_title=axis_label,
                          bargap=0,margin=dict(l=40,r=20,t=70,b=45))
        lo,hi=_axis_limits_for_column(column,df[column],pad_fraction=.03)
        if lo is not None or hi is not None:
            fig.update_xaxes(range=[lo,hi],autorangeoptions=dict(minallowed=lo,maxallowed=hi))
        return fig
    data = df[[column]].dropna().copy()
    weight = "_record_count" if record_counts else "_duration_hours"
    axis_label = "Number of observations" if record_counts else "Hours"
    data[weight] = 1 if record_counts else native_interval_hours(df)
    fig = px.histogram(
        data,
        x=column,
        y=weight,
        histfunc="sum",
        nbins=bins,
        title=title,
        labels={column: unit, weight: axis_label},
        color_discrete_sequence=[metric_color(column)],
    )
    fig.update_layout(template=PLOT_TEMPLATE, yaxis_title=axis_label, margin=dict(l=40, r=20, t=70, b=45))
    lo, hi = _axis_limits_for_column(column, data[column], pad_fraction=0.03)
    if lo is not None or hi is not None:
        fig.update_xaxes(range=[lo, hi], autorangeoptions=dict(minallowed=lo, maxallowed=hi))
    return fig

def monthly_box_chart(df: pd.DataFrame, column: str, title: str, unit: str, violin: bool = False) -> go.Figure:
    """Create monthly boxplot/violin while preserving chronological year-months."""
    from . import longterm_chart_kernels as kernels
    if not violin and kernels.compact_admitted(df,column):
        chronological_multiyear=time_basis(df)==CHRONOLOGICAL and is_multiyear(df)
        summary,outliers=kernels.box_statistics(df,column,chronological_multiyear)
        base_color=metric_color(column)
        fig=go.Figure(go.Box(x=summary.period.tolist(),q1=summary.q1.to_numpy(),
            median=summary["median"].to_numpy(),q3=summary.q3.to_numpy(),
            lowerfence=summary.lower.to_numpy(),upperfence=summary.upper.to_numpy(),
            boxpoints=False,marker_color=base_color,line_color=base_color,
            customdata=summary[["count","minimum","maximum"]].to_numpy(),
            meta={"r245a_reduction":"box","quartile_method":"Plotly linear / Langford 10"},
            showlegend=False))
        if len(outliers):
            fig.add_trace(go.Scattergl(x=outliers.period.tolist(),y=outliers.value.to_numpy(),
                mode="markers",marker=dict(color=base_color,size=4),name="Outliers",
                meta={"r245a_reduction":"box_outliers"},showlegend=False))
        fig=apply_common_layout(fig,title,"Period" if chronological_multiyear else "Month",unit)
        fig.update_xaxes(categoryorder="array",categoryarray=summary.period.tolist() if chronological_multiyear else MONTH_LABELS)
        return _apply_axis_constraints(fig,column=column,y_values=df[column])
    data = monthly_box_data(df, column)
    chronological_multiyear = time_basis(df) == CHRONOLOGICAL and is_multiyear(df)
    if chronological_multiyear:
        x_column = "period_name"
        x_label = "Period"
    else:
        data["month_name"] = pd.Categorical(data["month_name"], MONTH_LABELS, ordered=True)
        x_column = "month_name"
        x_label = "Month"
    base_color = metric_color(column)
    if violin:
        fig = px.violin(data, x=x_column, y=column, box=True, points=False, title=title)
        fig.update_traces(marker_color=base_color, line_color=base_color, fillcolor=rgba(base_color, 0.24))
    else:
        fig = px.box(data, x=x_column, y=column, title=title)
        fig.update_traces(marker_color=base_color, line_color=base_color)
    fig = apply_common_layout(fig, title, x_label, unit)
    if not chronological_multiyear:
        fig.update_xaxes(categoryorder="array", categoryarray=MONTH_LABELS)
    return _apply_axis_constraints(fig, column=column, y_values=data[column])

def threshold_bar_chart(counts: pd.DataFrame, title: str, unit: str = "hours") -> go.Figure:
    """Create a threshold bar chart using the aggregation's explicit time semantics."""
    column = counts.columns[0]
    aggregation = str(counts.attrs.get("aggregation", ""))
    basis = time_basis(counts)
    data = counts.copy()
    if aggregation:
        labels = display_period_labels(data.index, aggregation, basis)
    else:
        labels = [str(value) for value in data.index]
    data = data.reset_index(drop=False)
    data["Period"] = labels
    categoryarray = None
    if aggregation == "Monthly" and not (
        isinstance(counts.index, pd.DatetimeIndex)
        and basis == CHRONOLOGICAL
        and is_multiyear(counts.index)
    ):
        categoryarray = MONTH_LABELS
    fig = px.bar(data, x="Period", y=column, title=title, color_discrete_sequence=[semantic_color_from_text(title)])
    if "observation_population" in counts.attrs:
        fig.update_layout(meta={"observation_population":counts.attrs["observation_population"]})
    fig.update_layout(template=PLOT_TEMPLATE, xaxis_title="Period", yaxis_title=unit, margin=dict(l=40, r=20, t=70, b=45))
    if categoryarray is not None:
        fig.update_xaxes(categoryorder="array", categoryarray=categoryarray)
    fig.update_yaxes(range=[0, max(float(data[column].max()) * 1.05, 1.0)], autorangeoptions=dict(minallowed=0))
    from .calendar_heatmap_axes import set_period_axis_scope,apply_monthly_axes
    set_period_axis_scope(fig,context={"first timestamp":counts.attrs.get("period_source_first"),"last timestamp":counts.attrs.get("period_source_last")},aggregation=aggregation)
    return apply_monthly_axes(fig)

PAIRED_SCATTER_COLOR = "#2563EB"
PAIRED_SCATTER_SVG_LIMIT = 20000

def paired_scatter_chart(x_values,y_values,title,x_label,y_label):
    """Finite coincident observations; explicit colour independent of theme.

    SVG avoids WebGL context exhaustion for ordinary annual datasets and
    static reports. Larger datasets retain WebGL, without dropping records.
    """
    x=pd.to_numeric(x_values,errors="coerce")
    y=pd.to_numeric(y_values,errors="coerce")
    ok=np.isfinite(x)&np.isfinite(y)
    if not ok.any():raise ValueError("No finite paired observations.")
    x=x[ok];y=y[ok]
    trace=go.Scatter if len(x)<=PAIRED_SCATTER_SVG_LIMIT else go.Scattergl
    fig=go.Figure(trace(x=x.to_numpy(dtype=float),y=y.to_numpy(dtype=float),mode="markers",
        marker=dict(color=PAIRED_SCATTER_COLOR,size=5 if len(x)<=500 else 4,opacity=.7 if len(x)<=500 else .55),
        name="Paired observations",showlegend=False,
        hovertemplate=x_label+": %{x:.2f}<br>"+y_label+": %{y:.2f}<extra></extra>"))
    return fig.update_layout(template=PLOT_TEMPLATE,title=title,xaxis_title=x_label,yaxis_title=y_label,
        margin=dict(l=40,r=20,t=70,b=45))

def scatter_chart(
    df: pd.DataFrame,
    x: str,
    y: str,
    color: str | None,
    title: str,
    x_label: str,
    y_label: str,
) -> go.Figure:
    """Create a general scatter chart for climate-variable relationships."""
    data = df[[x, y] + ([color] if color else [])].dropna().copy()
    if color=="month_index":
        from calendar import month_abbr
        data["Month"]=data[color].map(lambda v:month_abbr[int(v)] if 1<=int(v)<=12 else "")
        color="Month"
    if color is None and not data.empty and (np.isfinite(pd.to_numeric(data[x],errors="coerce"))&np.isfinite(pd.to_numeric(data[y],errors="coerce"))).any():
        fig=paired_scatter_chart(data[x],data[y],title,x_label,y_label)
    else:
        fig = px.scatter(data, x=x, y=y, color=color, opacity=0.65, title=title,
                         render_mode="svg" if len(data)<=PAIRED_SCATTER_SVG_LIMIT else "webgl",
                         color_discrete_sequence=[PAIRED_SCATTER_COLOR] if color is None else None)
    fig.update_layout(template=PLOT_TEMPLATE, xaxis_title=x_label, yaxis_title=y_label, margin=dict(l=40, r=20, t=70, b=45))
    lo, hi = _axis_limits_for_column(x, data[x])
    if lo is not None or hi is not None:
        fig.update_xaxes(range=[lo, hi], autorangeoptions=dict(minallowed=lo, maxallowed=hi))
    return _apply_axis_constraints(fig, y_column=y, y_values=data[y])


def _psychrometric_point_from_td(t_c: float, d_g_kg: float, chart_type: str) -> tuple[float, float]:
    """Return chart coordinates for a dry-bulb temperature and humidity-ratio point."""
    w = max(float(d_g_kg), 0.0) / 1000.0
    if chart_type == "i-d":
        return float(d_g_kg), psychrolib.GetMoistAirEnthalpy(float(t_c), w) / 1000.0
    return float(t_c), float(d_g_kg)


def _humidity_ratio_from_t_rh(t_c: float, rh_pct: float, pressure_pa: float) -> float:
    """Return humidity ratio in g/kg dry air for temperature and relative humidity."""
    rh = max(0.0, min(1.0, float(rh_pct) / 100.0))
    return humidity_ratio(float(t_c), rh, float(pressure_pa)) * 1000.0


def _sat_humidity_ratio_g_kg(t_c: float, pressure_pa: float) -> float:
    """Return saturated humidity ratio in g/kg dry air for a dry-bulb temperature."""
    if current_water_curve() is None:
        return psychrolib.GetSatHumRatio(float(t_c), float(pressure_pa)) * 1000.0
    return humidity_ratio(float(t_c), 1., float(pressure_pa)) * 1000.0


def _humidity_ratio_from_enthalpy_t(h_kj_kg: float, t_c: float) -> float:
    """Return humidity ratio in g/kg from moist-air enthalpy and dry-bulb temperature."""
    denominator = 2501.0 + 1.86 * float(t_c)
    if abs(denominator) < 1e-9:
        return np.nan
    return (float(h_kj_kg) - 1.006 * float(t_c)) / denominator * 1000.0


def _heat_index_celsius(t_c: float, rh_pct: float) -> float:
    """Return heat index in °C using the NOAA/Rothfusz regression.

    The regression is evaluated in IP units and converted back to SI. It is used
    here as a screening overlay for hot-humid outdoor-air conditions.
    """
    t_f = float(t_c) * 9.0 / 5.0 + 32.0
    rh = float(rh_pct)
    hi_f = (
        -42.379
        + 2.04901523 * t_f
        + 10.14333127 * rh
        - 0.22475541 * t_f * rh
        - 0.00683783 * t_f * t_f
        - 0.05481717 * rh * rh
        + 0.00122874 * t_f * t_f * rh
        + 0.00085282 * t_f * rh * rh
        - 0.00000199 * t_f * t_f * rh * rh
    )
    return (hi_f - 32.0) * 5.0 / 9.0



GIVONI_ZONE_NAMES: dict[int, str] = {
    1: "Comfort zone",
    2: "Permissible comfort zone",
    3: "Heating by internal gains",
    4: "Passive solar heating",
    5: "Active solar heating",
    6: "Humidification",
    7: "Conventional heating",
    8: "Solar protection",
    9: "Cooling by high thermal mass",
    10: "Evaporative cooling",
    11: "Cooling by high thermal mass with night ventilation",
    12: "Cooling by natural and mechanical ventilation",
    13: "Air conditioning",
    14: "Conventional dehumidification",
}

GIVONI_ZONE_STRATEGIES: dict[int, str] = {
    1: "Core comfort region where passive operation may be sufficient if indoor conditions can be kept close to outdoor psychrometric conditions.",
    2: "Extended comfort region; acceptable conditions become more likely with acclimatization, adaptive behaviour or low-energy support.",
    3: "Cool conditions where internal gains from people, equipment and lighting may move indoor conditions toward comfort.",
    4: "Cold-to-mild conditions where useful passive solar gains can extend the comfort period.",
    5: "Colder conditions where active solar or auxiliary heating support is usually required.",
    6: "Very dry conditions where humidification may be relevant if indoor humidity targets are important.",
    7: "Cold conditions outside passive-solar reach; conventional heating or strong heat recovery is typically indicated.",
    8: "Warm-to-hot conditions where solar protection is a primary envelope and façade strategy.",
    9: "Warm conditions where high thermal mass can dampen daytime peaks if the diurnal range is useful.",
    10: "Hot-dry conditions where evaporative cooling has climatic potential.",
    11: "Hot conditions where high thermal mass combined with night ventilation can extend comfort.",
    12: "Warm conditions where natural or mechanical air movement can extend comfort.",
    13: "Hot or hot-humid conditions where mechanical cooling is likely.",
    14: "Very humid conditions where dehumidification is likely to be required.",
}

# Manual Givoni-Milne zone definitions supplied by the user.  Points are
# expressed in dry-bulb temperature and either relative humidity, humidity ratio,
# or a humidity-ratio reference point.  They are resolved using the active chart
# pressure, then converted to the selected chart axes.
GIVONI_COLD_MIN_C = -40.0
GIVONI_COLD_JOIN_C = -10.0
GIVONI_COLD_RH_PCT = 20.0

GIVONI_ZONE_DATA: dict[int, dict[str, object]] = {
    1: {
        "points": [
            (21.0, {"rh_percent": 20.0}),
            (26.0, {"rh_percent": 20.0}),
            (26.0, {"rh_percent": 50.0}),
            (24.0, {"rh_percent": 75.0}),
            (21.0, {"rh_percent": 75.0}),
        ],
        "edges": ["constant_rh", "constant_t", "straight", "constant_rh", "constant_t"],
        "spline": False,
    },
    2: {
        "points": [
            (20.0, {"rh_percent": 20.0}),
            (27.0, {"rh_percent": 20.0}),
            (27.0, {"rh_percent": 50.0}),
            (24.5, {"rh_percent": 80.0}),
            (20.0, {"rh_percent": 80.0}),
        ],
        "edges": ["constant_rh", "constant_t", "straight", "constant_rh", "constant_t"],
        "spline": False,
    },
    3: {
        "points": [
            (13.5, {"w_g_per_kg": 0.0}),
            (13.5, {"rh_percent": 100.0}),
            (20.0, {"rh_percent": 100.0}),
            (20.0, {"w_g_per_kg": 0.0}),
        ],
        "edges": ["constant_t", "saturation_curve", "constant_t", "constant_w"],
        "spline": False,
    },
    4: {
        "points": [
            (13.5, {"w_g_per_kg": 0.0}),
            (13.5, {"rh_percent": 100.0}),
            (7.0, {"rh_percent": 100.0}),
            (7.0, {"w_g_per_kg": 0.0}),
        ],
        "edges": ["constant_t", "saturation_curve", "constant_t", "constant_w"],
        "spline": False,
    },
    5: {
        "points": [
            (1.5, {"w_g_per_kg": 0.0}),
            (1.5, {"rh_percent": 100.0}),
            (7.0, {"rh_percent": 100.0}),
            (7.0, {"w_g_per_kg": 0.0}),
        ],
        "edges": ["constant_t", "saturation_curve", "constant_t", "constant_w"],
        "spline": False,
    },
    6: {
        "points": [
            (GIVONI_COLD_MIN_C, {"w_g_per_kg": 0.0}),
            (GIVONI_COLD_MIN_C, {"rh_percent": GIVONI_COLD_RH_PCT}),
            (GIVONI_COLD_JOIN_C, {"rh_percent": GIVONI_COLD_RH_PCT}),
            (1.5, {"rh_percent": 20.0}),
            (7.0, {"rh_percent": 40.0}),
            (12.0, {"rh_percent": 40.0}),
            (14.0, {"same_w_as": (12.0, 40.0)}),
            (15.0, {"rh_percent": 20.0}),
            (20.0, {"rh_percent": 10.0}),
            (23.0, {"rh_percent": 0.0}),
        ],
        "edges": None,
        "spline": True,
    },
    7: {
        "points": [
            (1.5, {"w_g_per_kg": 0.0}),
            (1.5, {"rh_percent": 100.0}),
            (GIVONI_COLD_JOIN_C, {"rh_percent": 100.0}),
            (GIVONI_COLD_MIN_C, {"rh_percent": 100.0}),
            (GIVONI_COLD_MIN_C, {"w_g_per_kg": 0.0}),
        ],
        "edges": ["constant_t", "saturation_curve", "saturation_curve", "constant_t", "constant_w"],
        "spline": False,
    },
    8: {
        "points": [
            (20.0, {"w_g_per_kg": 0.0}),
            (20.0, {"rh_percent": 100.0}),
            (50.0, {"rh_percent": 100.0}),
            (50.0, {"w_g_per_kg": 0.0}),
        ],
        "edges": ["constant_t", "saturation_curve", "constant_t", "constant_w"],
        "spline": False,
    },
    9: {
        "points": [
            (20.0, {"rh_percent": 20.0}),
            (27.0, {"rh_percent": 20.0}),
            (27.0, {"rh_percent": 50.0}),
            (24.5, {"rh_percent": 80.0}),
            (31.5, {"same_w_as": (24.5, 80.0)}),
            (32.0, {"rh_percent": 50.0}),
            (36.0, {"rh_percent": 30.0}),
            (36.0, {"same_w_as": (20.0, 20.0)}),
        ],
        "edges": ["constant_rh", "constant_t", "straight", "constant_w", "straight", "straight", "constant_t", "constant_w"],
        "spline": False,
    },
    10: {
        "points": [
            (20.0, {"rh_percent": 20.0}),
            (27.0, {"rh_percent": 20.0}),
            (27.0, {"rh_percent": 50.0}),
            (24.5, {"rh_percent": 80.0}),
            (38.5, {"rh_percent": 20.0}),
            (40.5, {"rh_percent": 10.0}),
            (40.5, {"w_g_per_kg": 0.0}),
            (26.0, {"w_g_per_kg": 0.0}),
        ],
        "edges": ["constant_rh", "constant_t", "straight", "straight", "straight", "constant_t", "constant_w", "straight"],
        "spline": False,
    },
    11: {
        "points": [
            (32.0, {"rh_percent": 50.0}),
            (40.0, {"same_w_as": (32.0, 50.0)}),
            (43.5, {"rh_percent": 20.0}),
            (43.5, {"same_w_as": (20.0, 20.0)}),
            (36.0, {"same_w_as": (20.0, 20.0)}),
            (36.0, {"rh_percent": 30.0}),
        ],
        "edges": ["constant_w", "straight", "constant_t", "constant_w", "constant_t", "straight"],
        "spline": False,
    },
    12: {
        "points": [
            (27.0, {"rh_percent": 20.0}),
            (27.0, {"rh_percent": 50.0}),
            (24.5, {"rh_percent": 80.0}),
            (20.0, {"rh_percent": 80.0}),
            (20.0, {"rh_percent": 100.0}),
            (27.0, {"rh_percent": 100.0}),
            (29.0, {"rh_percent": 80.0}),
            (32.0, {"rh_percent": 50.0}),
            (32.0, {"rh_percent": 20.0}),
        ],
        "edges": ["constant_t", "straight", "constant_rh", "constant_t", "saturation_curve", "straight", "straight", "constant_t", "constant_rh"],
        "spline": False,
    },
    13: {
        "points": [
            (32.0, {"rh_percent": 50.0}),
            (29.0, {"rh_percent": 80.0}),
            (50.0, {"rh_percent": 80.0}),
            (50.0, {"w_g_per_kg": 0.0}),
            (40.5, {"w_g_per_kg": 0.0}),
            (40.5, {"same_w_as": (20.0, 20.0)}),
            (43.5, {"same_w_as": (20.0, 20.0)}),
            (43.5, {"rh_percent": 20.0}),
            (40.0, {"same_w_as": (32.0, 50.0)}),
        ],
        "edges": ["straight", "constant_rh", "constant_t", "constant_w", "constant_t", "constant_w", "constant_t", "straight", "constant_w"],
        "spline": False,
    },
    14: {
        "points": [
            (29.0, {"rh_percent": 80.0}),
            (27.0, {"rh_percent": 100.0}),
            (50.0, {"rh_percent": 100.0}),
            (50.0, {"rh_percent": 80.0}),
        ],
        "edges": ["straight", "saturation_curve", "constant_t", "constant_rh"],
        "spline": False,
    },
}

GIVONI_DRAW_ORDER: list[int] = [8, 7, 5, 4, 3, 6, 2, 1, 9, 10, 11, 12, 13, 14]
GIVONI_LABEL_POSITIONS: dict[int, tuple[float, float]] = {
    1: (23.5, 8.0),
    2: (24.0, 9.1),
    3: (16.8, 6.1),
    4: (10.2, 4.1),
    5: (4.2, 2.6),
    6: (9.2, 1.2),
    7: (-4.2, 1.5),
    8: (35.0, 14.7),
    9: (28.7, 8.9),
    10: (34.6, 5.8),
    11: (38.3, 9.7),
    12: (26.1, 12.5),
    13: (40.9, 12.0),
    14: (38.9, 27.1),
}

GIVONI_ZONE_COLORS: dict[int, tuple[str, str, str]] = {
    1: ("#16a34a", "rgba(22,163,74,0.12)", "Comfort"),
    2: ("#059669", "rgba(5,150,105,0.08)", "Permissible"),
    3: ("#f97316", "rgba(249,115,22,0.08)", "Internal gains"),
    4: ("#eab308", "rgba(234,179,8,0.08)", "Passive solar"),
    5: ("#3b82f6", "rgba(59,130,246,0.07)", "Active solar"),
    6: ("#d946ef", "rgba(217,70,239,0.07)", "Humidification"),
    7: ("#7e22ce", "rgba(126,34,206,0.07)", "Heating"),
    8: ("#f59e0b", "rgba(245,158,11,0.055)", "Solar protection"),
    9: ("#6366f1", "rgba(99,102,241,0.075)", "High thermal mass"),
    10: ("#ef4444", "rgba(239,68,68,0.085)", "Evaporative cooling"),
    11: ("#f43f5e", "rgba(244,63,94,0.08)", "Mass + night vent."),
    12: ("#0ea5e9", "rgba(14,165,233,0.075)", "Ventilation"),
    13: ("#be123c", "rgba(190,18,60,0.06)", "Air conditioning"),
    14: ("#9d174d", "rgba(157,23,77,0.06)", "Dehumidification"),
}

GIVONI_OUTLINE_COLOR = "rgba(30,58,138,0.92)"

# Backwards-compatible list used by the report and by any earlier call sites.
GIVONI_MILNE_ZONES: list[dict[str, object]] = [
    {
        "zone_id": zone_id,
        "name": GIVONI_ZONE_NAMES[zone_id],
        "label": GIVONI_ZONE_COLORS[zone_id][2],
        "strategy": GIVONI_ZONE_STRATEGIES[zone_id],
    }
    for zone_id in sorted(GIVONI_ZONE_NAMES)
]


def _resolve_givoni_point(point_spec: tuple[float, object], pressure_pa: float) -> tuple[float, float]:
    """Resolve a Givoni point specification to dry-bulb temperature and humidity ratio."""
    t_c, spec = point_spec
    if isinstance(spec, (int, float)):
        return float(t_c), _humidity_ratio_from_t_rh(float(t_c), float(spec), pressure_pa)
    if not isinstance(spec, dict):
        raise ValueError(f"Unsupported Givoni point specification: {point_spec}")
    if "rh_percent" in spec:
        return float(t_c), _humidity_ratio_from_t_rh(float(t_c), float(spec["rh_percent"]), pressure_pa)
    if "w_g_per_kg" in spec:
        return float(t_c), float(spec["w_g_per_kg"])
    if "same_w_as" in spec:
        ref_t, ref_rh = spec["same_w_as"]
        return float(t_c), _humidity_ratio_from_t_rh(float(ref_t), float(ref_rh), pressure_pa)
    raise ValueError(f"Unsupported Givoni point specification: {point_spec}")


def _sample_givoni_segment(
    point_a: tuple[float, object],
    point_b: tuple[float, object],
    edge_type: str,
    pressure_pa: float,
    n: int = 120,
) -> tuple[np.ndarray, np.ndarray]:
    """Sample a Givoni boundary segment while preserving RH and saturation curves."""
    t_a, w_a = _resolve_givoni_point(point_a, pressure_pa)
    t_b, w_b = _resolve_givoni_point(point_b, pressure_pa)
    if edge_type == "constant_rh":
        spec = point_a[1]
        rh = float(spec["rh_percent"] if isinstance(spec, dict) else spec)
        t = np.linspace(t_a, t_b, n)
        w = np.array([_humidity_ratio_from_t_rh(float(tt), rh, pressure_pa) for tt in t], dtype=float)
        return t, w
    if edge_type == "saturation_curve":
        t = np.linspace(t_a, t_b, n)
        w = np.array([_sat_humidity_ratio_g_kg(float(tt), pressure_pa) for tt in t], dtype=float)
        return t, w
    if edge_type == "constant_t":
        w = np.linspace(w_a, w_b, n)
        t = np.full_like(w, t_a, dtype=float)
        return t, w
    if edge_type == "constant_w":
        t = np.linspace(t_a, t_b, n)
        w = np.full_like(t, w_a, dtype=float)
        return t, w
    if edge_type == "straight":
        t = np.linspace(t_a, t_b, n)
        w = np.linspace(w_a, w_b, n)
        return t, w
    raise ValueError(f"Unsupported Givoni edge type: {edge_type}")


def _build_givoni_zone_path(zone_id: int, pressure_pa: float, use_clip: bool = True) -> tuple[np.ndarray, np.ndarray]:
    """Build a dense dry-bulb / humidity-ratio path for a Givoni zone."""
    zone = GIVONI_ZONE_DATA[zone_id]
    points = list(zone["points"])
    if bool(zone.get("spline", False)):
        left_bottom = points[0]
        upper_points = points[1:]
        left_t, _ = _resolve_givoni_point(left_bottom, pressure_pa)
        upper_xy = np.array([_resolve_givoni_point(p, pressure_pa) for p in upper_points], dtype=float)
        upper_t = upper_xy[:, 0]
        upper_w = upper_xy[:, 1]
        if zone_id == 6:
            # Preserve the exact existing warm-side interpolation and append
            # a genuine constant-RH curve, not a straight extrapolation.
            warm_t = np.linspace(GIVONI_COLD_JOIN_C, float(np.max(upper_t)), 450)
            warm_w = np.interp(warm_t, upper_t[1:], upper_w[1:])
            cold_t = np.linspace(GIVONI_COLD_MIN_C, GIVONI_COLD_JOIN_C, 601)
            cold_w = np.array([_humidity_ratio_from_t_rh(float(t), GIVONI_COLD_RH_PCT, pressure_pa)
                               for t in cold_t], dtype=float)
            dense_t = np.concatenate([cold_t[:-1], warm_t])
            dense_w = np.concatenate([cold_w[:-1], warm_w])
        else:
            dense_t = np.linspace(float(np.min(upper_t)), float(np.max(upper_t)), 450)
            dense_w = np.interp(dense_t, upper_t, upper_w)
        left_vertical_t = np.array([left_t, left_t], dtype=float)
        left_vertical_w = np.array([0.0, upper_w[0]], dtype=float)
        bottom_t = np.linspace(dense_t[-1], left_t, 160)
        bottom_w = np.zeros_like(bottom_t)
        t_path = np.concatenate([left_vertical_t, dense_t, bottom_t])
        w_path = np.concatenate([left_vertical_w, dense_w, bottom_w])
    else:
        edge_types = list(zone["edges"])
        all_t: list[float] = []
        all_w: list[float] = []
        for idx, edge_type in enumerate(edge_types):
            p0 = points[idx]
            p1 = points[(idx + 1) % len(points)]
            n = 601 if zone_id == 7 and p0[0] == GIVONI_COLD_JOIN_C and p1[0] == GIVONI_COLD_MIN_C else 120
            t, w = _sample_givoni_segment(p0, p1, str(edge_type), pressure_pa, n=n)
            if idx > 0:
                t = t[1:]
                w = w[1:]
            all_t.extend(t.tolist())
            all_w.extend(w.tolist())
        t_path = np.asarray(all_t, dtype=float)
        w_path = np.asarray(all_w, dtype=float)
    if use_clip:
        w_sat = np.array([_sat_humidity_ratio_g_kg(float(t), pressure_pa) for t in t_path], dtype=float)
        # Zone 7 is bounded by the physical saturation curve, including
        # saturated states. Preserve legacy visual clipping for other zones.
        clip_factor = 1.0 if zone_id == 7 else 0.998
        w_path = np.minimum(np.maximum(w_path, 0.0), np.maximum(0.0, w_sat * clip_factor))
    return t_path, w_path


def _zone_path_for_chart(zone_id: int, chart_type: str, pressure_pa: float) -> tuple[list[float], list[float]]:
    """Convert a Givoni zone path to the current psychrometric chart axes."""
    t_path, w_path = _build_givoni_zone_path(zone_id, pressure_pa, use_clip=True)
    xs: list[float] = []
    ys: list[float] = []
    for t_c, d_g_kg in zip(t_path, w_path, strict=False):
        x, y = _psychrometric_point_from_td(float(t_c), float(d_g_kg), chart_type)
        xs.append(x)
        ys.append(y)
    return xs, ys


def _add_givoni_milne_overlay(
    fig: go.Figure,
    chart_type: str,
    pressure_pa: float,
    shown_zone_names: list[str] | None = None,
) -> None:
    """Add the manually mapped Givoni-Milne bioclimatic zones.

    Every zone is drawn as a Plotly legend item.  Clicking a zone name in the
    legend toggles the fill/outline and its numerical label as a group.
    """
    allowed_names = set(shown_zone_names or [])
    use_name_filter = bool(shown_zone_names)
    for draw_idx, zone_id in enumerate(GIVONI_DRAW_ORDER):
        zone_name = GIVONI_ZONE_NAMES[zone_id]
        if use_name_filter and zone_name not in allowed_names:
            continue
        line_color, fill_color, short_label = GIVONI_ZONE_COLORS[zone_id]
        xs, ys = _zone_path_for_chart(zone_id, chart_type, pressure_pa)
        legend_group = f"givoni_zone_{zone_id}"
        fig.add_trace(
            go.Scatter(
                x=xs,
                y=ys,
                mode="lines",
                name=f"{zone_id}. {zone_name}",
                legend="legend2",
                legendgroup=legend_group,
                legendrank=zone_id,
                showlegend=True,
                line=dict(width=1.65, color=GIVONI_OUTLINE_COLOR, dash="dash"),
                fill="toself",
                fillcolor=fill_color,
                hovertemplate=f"{zone_id}. {zone_name}<extra></extra>",
                hoverlabel=dict(namelength=0),
                hoveron="fills",
            )
        )
        t_label, w_label = GIVONI_LABEL_POSITIONS[zone_id]
        label_x, label_y = _psychrometric_point_from_td(t_label, w_label, chart_type)
        fig.add_trace(
            go.Scatter(
                x=[label_x],
                y=[label_y],
                mode="markers+text",
                marker=dict(size=19, color="white", line=dict(color=GIVONI_OUTLINE_COLOR, width=1.3)),
                text=[str(zone_id)],
                textfont=dict(size=9, color=line_color),
                textposition="middle center",
                name=f"{zone_id}. {short_label} label",
                legend="legend2",
                legendgroup=legend_group,
                legendrank=zone_id,
                showlegend=False,
                hovertemplate=f"{zone_id}. {zone_name}<extra></extra>",
                hoverlabel=dict(namelength=0),
            )
        )


def _point_in_polygon(x: np.ndarray, y: np.ndarray, polygon: list[tuple[float, float]]) -> np.ndarray:
    """Return a Boolean mask indicating whether points lie inside a polygon."""
    poly = np.asarray(polygon, dtype=float)
    px = poly[:, 0]
    py = poly[:, 1]
    inside = np.zeros_like(x, dtype=bool)
    j = len(poly) - 1
    for i in range(len(poly)):
        intersects = ((py[i] > y) != (py[j] > y)) & (x < (px[j] - px[i]) * (y - py[i]) / ((py[j] - py[i]) + 1e-12) + px[i])
        inside ^= intersects
        j = i
    return inside


def _givoni_zone_membership(zone_id: int, x: np.ndarray, y: np.ndarray,
                            pressure_pa: float) -> np.ndarray:
    """Shared T-d classification; i-d is only a coordinate transformation.

    The new cold boundaries use the same physical functions as the path
    renderer, including endpoints, without polygon chord approximation at
    exactly 20% RH or saturation. The warm zone 6 polygon remains unchanged.
    """
    if zone_id == 7:
        # The entire heating zone is an analytic temperature/saturation band.
        mask = np.zeros_like(x, dtype=bool)
    else:
        t_path, w_path = _build_givoni_zone_path(zone_id, pressure_pa, use_clip=True)
        mask = _point_in_polygon(x, y, list(zip(t_path, w_path, strict=False)))
    if zone_id not in (6, 7):
        return mask
    upper_t = GIVONI_COLD_JOIN_C if zone_id == 6 else 1.5
    candidate = np.isfinite(x) & np.isfinite(y) & (x >= GIVONI_COLD_MIN_C) & (x <= upper_t)
    # Calculate unique temperatures only; hourly humidity coordinates remain
    # source-derived and are not reprojected to the reference pressure.
    temps, inverse = np.unique(x[candidate], return_inverse=True)
    if zone_id == 6:
        limits = np.array([_humidity_ratio_from_t_rh(float(t), GIVONI_COLD_RH_PCT, pressure_pa)
                           for t in temps])
    else:
        limits = np.array([_sat_humidity_ratio_g_kg(float(t), pressure_pa) for t in temps])
    mask[candidate] = (y[candidate] >= 0.0) & (y[candidate] <= limits[inverse] + 1e-10)
    return mask


@source_humidity_chart
def givoni_milne_zone_table(df: pd.DataFrame, pressure_pa: float = DEFAULT_PRESSURE_PA) -> pd.DataFrame:
    """Return physical-duration hours for each manually mapped Givoni-Milne zone.

    The zones overlap by design. Therefore percentages are not mutually
    exclusive and should be read as strategy-potential durations, not as a sum
    to 100 percent. The reference pressure must match the chart guides;
    original source-derived humidity coordinates are retained.
    """
    pressure_pa = float(pressure_pa)
    if not np.isfinite(pressure_pa) or not 30000.0 <= pressure_pa <= 120000.0:
        raise ValueError("Givoni reference pressure must be within 30000...120000 Pa.")
    data = df[["dry_bulb_temperature_c", "humidity_ratio_g_kg"]].replace([np.inf, -np.inf], np.nan).dropna()
    data = data.loc[data["humidity_ratio_g_kg"].ge(0)]
    if data.empty:
        return pd.DataFrame(columns=["zone", "hours", "share_pct", "design_response"])
    from .aggregations import observation_probability
    hours_per_record = native_interval_hours(df)
    x = data["dry_bulb_temperature_c"].to_numpy(dtype=float)
    y = data["humidity_ratio_g_kg"].to_numpy(dtype=float)
    rows = []
    membership_count = np.zeros(len(data), dtype=np.int16)
    for zone_id in GIVONI_DRAW_ORDER:
        mask = _givoni_zone_membership(zone_id, x, y, pressure_pa)
        membership_count += mask.astype(np.int16)
        stats = observation_probability(pd.Series(mask, index=data.index))
        hours = stats["exceeding"] * hours_per_record
        rows.append(
            {
                "zone": f"{zone_id}. {GIVONI_ZONE_NAMES[zone_id]}",
                "hours": hours,
                "share_pct": stats["probability"] * 100.0,
                "design_response": GIVONI_ZONE_STRATEGIES[zone_id],
            }
        )
    table = pd.DataFrame(rows).sort_values("hours", ascending=False)
    table.attrs.update(valid_hours=len(data)*hours_per_record,
                       selected_hours=len(df)*hours_per_record,
                       missing_hours=(len(df)-len(data))*hours_per_record,
                       unique_zone_hours=float((membership_count > 0).sum())*hours_per_record,
                       overlapping_hours=float((membership_count > 1).sum())*hours_per_record,
                       unclassified_hours=float((membership_count == 0).sum())*hours_per_record)
    return table


def _add_line(fig: go.Figure, xs: list[float], ys: list[float], name: str, dash: str = "dot", width: float = 0.55) -> None:
    """Add a low-emphasis psychrometric construction line."""
    if len(xs) < 2 or len(ys) < 2:
        return
    fig.add_trace(
        go.Scatter(
            x=xs,
            y=ys,
            mode="lines",
            name=name,
            legendgroup="Chart metrics",
            line=dict(width=width, color="rgba(75,85,99,0.38)", dash=dash),
            hoverinfo="skip",
            showlegend=False,
        )
    )


def _add_psychrometric_metric_layers(
    fig: go.Figure,
    chart_type: str,
    pressure_pa: float,
    t_range: tuple[float, float] | None,
    d_range: tuple[float, float] | None,
    h_range: tuple[float, float] | None,
    metric_layers: list[str] | None,
) -> None:
    """Add selectable psychrometric metric lines to the chart."""
    layers = set(metric_layers or [])
    if current_water_curve() is not None:
        layers.discard("Wet-bulb temperature")
    t_min, t_max = t_range or (-10.0, 50.0)
    d_min, d_max = d_range or (0.0, 35.0)
    h_min, h_max = h_range or (-20.0, 130.0)
    t_min, t_max = guide_temperature_range(t_min,t_max)
    if t_min >= t_max:
        return
    t_values = np.arange(t_min, t_max, 0.75)
    t_values = np.append(t_values,t_max)

    if "Relative humidity" in layers:
        internal_type = "i-d" if chart_type == "i-d" else "T-d"
        for curve in psychrometric_rh_curves(internal_type, pressure_pa=pressure_pa, t_min_c=t_min, t_max_c=t_max):
            _add_line(fig, list(curve["x"]), list(curve["y"]), str(curve["label"]), dash="dash", width=0.75)

    if "Dry-bulb temperature" in layers:
        for t in np.arange(np.ceil(t_min / 5) * 5, np.floor(t_max / 5) * 5 + 0.1, 5):
            d_stop = min(d_max, _sat_humidity_ratio_g_kg(float(t), pressure_pa))
            d_values = np.linspace(max(0.0, d_min), max(d_stop, max(0.0, d_min)), 32)
            points = [_psychrometric_point_from_td(float(t), float(d), chart_type) for d in d_values]
            _add_line(fig, [p[0] for p in points], [p[1] for p in points], f"T {t:g} °C", dash="dot")

    if "Humidity ratio" in layers:
        for d in np.arange(np.floor(d_min / 5) * 5, np.ceil(d_max / 5) * 5 + 0.1, 5):
            if d < 0:
                continue
            points = []
            for t in t_values:
                if d <= _sat_humidity_ratio_g_kg(float(t), pressure_pa):
                    points.append(_psychrometric_point_from_td(float(t), float(d), chart_type))
            if points:
                _add_line(fig, [p[0] for p in points], [p[1] for p in points], f"d {d:g} g/kg", dash="dot")

    if "Wet-bulb temperature" in layers:
        for twb in np.arange(np.floor(t_min / 5) * 5, min(35.0, t_max) + 0.1, 5):
            points = []
            for t in t_values:
                if t < twb:
                    continue
                try:
                    w = psychrolib.GetHumRatioFromTWetBulb(float(t), float(twb), pressure_pa)
                    d = w * 1000.0
                except Exception:
                    continue
                if d_min <= d <= d_max and d <= _sat_humidity_ratio_g_kg(float(t), pressure_pa):
                    points.append(_psychrometric_point_from_td(float(t), float(d), chart_type))
            if points:
                _add_line(fig, [p[0] for p in points], [p[1] for p in points], f"Twb {twb:g} °C", dash="dash")

    if "Vapour pressure" in layers:
        for pv_kpa in [0.5, 1.0, 1.5, 2.0, 2.5, 3.0, 4.0]:
            pv = pv_kpa * 1000.0
            if pv >= pressure_pa:
                continue
            d = 0.621945 * pv / (pressure_pa - pv) * 1000.0
            points = []
            for t in t_values:
                if d_min <= d <= d_max and d <= _sat_humidity_ratio_g_kg(float(t), pressure_pa):
                    points.append(_psychrometric_point_from_td(float(t), float(d), chart_type))
            if points:
                _add_line(fig, [p[0] for p in points], [p[1] for p in points], f"Pv {pv_kpa:g} kPa", dash="dashdot")

    if "Specific volume" in layers:
        for volume in [0.75, 0.80, 0.85, 0.90, 0.95, 1.00, 1.05]:
            points = []
            for t in t_values:
                t_k = float(t) + 273.15
                d = ((volume * pressure_pa) / (287.042 * t_k) - 1.0) / 1.607858 * 1000.0
                if d_min <= d <= d_max and d <= _sat_humidity_ratio_g_kg(float(t), pressure_pa):
                    points.append(_psychrometric_point_from_td(float(t), float(d), chart_type))
            if points:
                _add_line(fig, [p[0] for p in points], [p[1] for p in points], f"v {volume:g}", dash="longdash")

    if "Enthalpy" in layers:
        for enthalpy in np.arange(np.floor(h_min / 10) * 10, np.ceil(h_max / 10) * 10 + 0.1, 10):
            points = []
            for t in t_values:
                d = _humidity_ratio_from_enthalpy_t(float(enthalpy), float(t))
                if d_min <= d <= d_max and d <= _sat_humidity_ratio_g_kg(float(t), pressure_pa):
                    points.append(_psychrometric_point_from_td(float(t), float(d), chart_type))
            if points:
                _add_line(fig, [p[0] for p in points], [p[1] for p in points], f"h {enthalpy:g}", dash="dash")


def _add_heat_index_overlay(
    fig: go.Figure,
    chart_type: str,
    pressure_pa: float,
    t_range: tuple[float, float] | None,
    d_range: tuple[float, float] | None,
    h_range: tuple[float, float] | None,
) -> None:
    """Add heat-index contour lines to the psychrometric chart."""
    t_min, t_max = t_range or (20.0, 50.0)
    d_min, d_max = d_range or (0.0, 35.0)
    h_min, h_max = h_range or (-20.0, 130.0)
    levels = [27.0, 32.0, 41.0, 54.0]
    t_values = np.arange(max(20.0, t_min), min(55.0, t_max) + 0.001, 0.25)
    for level in levels:
        points = []
        for t in t_values:
            rhs = np.arange(1.0, 101.0, 1.0)
            hi = np.array([_heat_index_celsius(float(t), float(rh)) for rh in rhs], dtype=float)
            if not (np.nanmin(hi) <= level <= np.nanmax(hi)):
                continue
            try:
                rh = float(np.interp(level, hi, rhs))
                d = _humidity_ratio_from_t_rh(float(t), rh, pressure_pa)
            except Exception:
                continue
            x, y = _psychrometric_point_from_td(float(t), float(d), chart_type)
            if chart_type == "T-d" and not (d_min <= y <= d_max):
                continue
            if chart_type == "i-d" and not (d_min <= x <= d_max and h_min <= y <= h_max):
                continue
            points.append((x, y))
        if points:
            fig.add_trace(
                go.Scatter(
                    x=[p[0] for p in points],
                    y=[p[1] for p in points],
                    mode="lines",
                    name=f"Heat index {level:.0f} °C",
                    legend="legend2",
                    legendgroup="Heat index",
                    legendrank=1000 + int(level),
                    line=dict(width=1.1, color="rgba(185,28,28,0.75)", dash="dash"),
                    hovertemplate=f"Heat index {level:.0f} °C<extra></extra>",
                )
            )


def _metric_colorscale(column: str | None) -> object:
    """Return the central semantic colorscale for psychrometric metric mapping."""
    return metric_colorscale(column)


def _unique_existing_columns(columns: list[str | None], df: pd.DataFrame) -> list[str]:
    """Return existing DataFrame column names while preserving order and removing duplicates."""
    unique: list[str] = []
    for column in columns:
        if column and column in df.columns and column not in unique:
            unique.append(column)
    return unique


def _sample_metric_color(value: float, vmin: float, vmax: float, colorscale: object) -> str:
    """Return an RGBA colour sampled from a Plotly colorscale."""
    if not np.isfinite(value):
        return "rgba(180,180,180,0.12)"
    if vmax <= vmin:
        pos = 0.5
    else:
        pos = max(0.0, min(1.0, (float(value) - vmin) / (vmax - vmin)))
    try:
        return sample_colorscale(colorscale, [pos])[0]
    except Exception:
        return sample_colorscale(metric_colorscale(None), [pos])[0]


def _add_psychrometric_tile_occupancy(
    fig: go.Figure,
    df: pd.DataFrame,
    chart_type: str,
    pressure_pa: float,
    t_range: tuple[float, float] | None,
    d_range: tuple[float, float] | None,
    h_range: tuple[float, float] | None,
    color_metric_column: str | None = None,
    color_metric_label: str = "Frequency [h]",
) -> None:
    """Draw 1 °C × 5 %RH tiles on the psychrometric chart layout.

    If ``color_metric_column`` is supplied, tile colour represents the average
    value of that metric in the cell. Otherwise it represents cell frequency.
    """
    base_columns = _unique_existing_columns(["dry_bulb_temperature_c", "relative_humidity_pct", color_metric_column], df)
    data = df[base_columns].dropna(subset=["dry_bulb_temperature_c", "relative_humidity_pct"]).copy()
    if data.empty:
        return
    data["temperature_bin_c"] = np.floor(data["dry_bulb_temperature_c"]).astype(int)
    data["rh_bin_pct"] = (np.floor(data["relative_humidity_pct"] / 5.0) * 5.0).clip(0, 95).astype(int)
    group_cols = ["temperature_bin_c", "rh_bin_pct"]
    hours_per_record = native_interval_hours(df)
    if color_metric_column and color_metric_column in data.columns:
        tiles = data.groupby(group_cols, observed=True).agg(records=("dry_bulb_temperature_c", "size"), value=(color_metric_column, "mean")).reset_index()
        tiles["hours"] = tiles["records"].astype(float) * hours_per_record
    else:
        tiles = data.groupby(group_cols, observed=True).size().reset_index(name="records")
        tiles["hours"] = tiles["records"].astype(float) * hours_per_record
        tiles["value"] = tiles["hours"]
        color_metric_label = "Frequency [h]"
    if t_range is not None:
        tiles = tiles[(tiles["temperature_bin_c"] >= t_range[0] - 1) & (tiles["temperature_bin_c"] <= t_range[1])]
    if tiles.empty:
        return
    vmin, vmax = _finite_min_max(tiles["value"])
    vmin = float(vmin if vmin is not None else 0.0)
    vmax = float(vmax if vmax is not None else max(float(tiles["value"].max()), 1.0))
    if color_metric_column is None:
        # Frequency is a duration density: keep the scale anchored at zero and
        # use the dedicated pale-to-saturated blue psychrometric palette.
        vmin = 0.0
        colorscale = PSYCHROMETRIC_TILE_COLORSCALE
    else:
        colorscale = _metric_colorscale(color_metric_column)
    for _, row in tiles.iterrows():
        t0 = float(row["temperature_bin_c"])
        t0,t1 = guide_temperature_range(t0,t0 + 1.0)
        if t0 >= t1:
            continue
        rh0 = float(row["rh_bin_pct"])
        rh1 = min(rh0 + 5.0, 100.0)
        corners_td = [
            (t0, _humidity_ratio_from_t_rh(t0, rh0, pressure_pa)),
            (t1, _humidity_ratio_from_t_rh(t1, rh0, pressure_pa)),
            (t1, _humidity_ratio_from_t_rh(t1, rh1, pressure_pa)),
            (t0, _humidity_ratio_from_t_rh(t0, rh1, pressure_pa)),
            (t0, _humidity_ratio_from_t_rh(t0, rh0, pressure_pa)),
        ]
        xs: list[float] = []
        ys: list[float] = []
        for t_c, d_g_kg in corners_td:
            x, y = _psychrometric_point_from_td(t_c, d_g_kg, chart_type)
            xs.append(x)
            ys.append(y)
        if d_range is not None and chart_type == "T-d" and (max(ys) < d_range[0] or min(ys) > d_range[1]):
            continue
        if h_range is not None and chart_type == "i-d" and (max(ys) < h_range[0] or min(ys) > h_range[1]):
            continue
        fill = _sample_metric_color(float(row["value"]), vmin, vmax, colorscale)
        fig.add_trace(
            go.Scatter(
                x=xs,
                y=ys,
                mode="lines",
                line=dict(width=0.28, color="rgba(30,64,175,0.28)"),
                fill="toself",
                fillcolor=fill,
                showlegend=False,
                hovertemplate=(
                    f"Temperature bin: {t0:.0f}...{t1:.0f} °C<br>"
                    f"RH bin: {rh0:.0f}...{rh1:.0f} %<br>"
                    f"Hours: {float(row['hours']):.2f}<br>"
                    f"{color_metric_label}: {float(row['value']):.2f}<extra></extra>"
                ),
            )
        )
    # Invisible marker used only to render a compact colorbar.
    fig.add_trace(
        go.Scatter(
            x=[None],
            y=[None],
            mode="markers",
            showlegend=False,
            marker=dict(
                color=[vmin, vmax],
                colorscale=colorscale,
                cmin=vmin,
                cmax=vmax,
                showscale=True,
                colorbar=dict(title=color_metric_label, orientation="h", x=0.36, y=-0.20, len=0.44, thickness=12, xanchor="center", yanchor="top"),
            ),
            hoverinfo="skip",
        )
    )


@source_humidity_chart
def psychrometric_chart(
    df: pd.DataFrame,
    chart_type: str = "T-d",
    pressure_pa: float = DEFAULT_PRESSURE_PA,
    show_rh_curves: bool = True,
    show_comfort_zone: bool = True,
    data_mode: str = "Climate zone",
    t_range: tuple[float, float] | None = None,
    d_range: tuple[float, float] | None = None,
    h_range: tuple[float, float] | None = None,
    metric_layers: list[str] | None = None,
    shown_bioclimatic_zones: list[str] | None = None,
    show_heat_index_overlay: bool = False,
    selected_months: list[int] | None = None,
    color_metric_column: str | None = None,
    color_metric_label: str = "Month",
    color_mode: str = "Month",
    zone_coverage: float = 0.90,
    zone_interior_style: str = "Density gradient",
    show_core_zone: bool = False,
    additional_contour_coverages: list[float] | None = None,
    year_mode: str = "All years combined",
    selected_years: list[int] | None = None,
) -> go.Figure:
    """Create a source-neutral psychrometric chart with climate-zone-first UX.

    Climate zones are smooth duration-weighted 2-D iso-density regions in the
    displayed psychrometric coordinates. The old selected-cell 90% mosaic is no
    longer used. Points remain available as a diagnostic representation.
    """
    fig = go.Figure()
    chart_type = "i-d" if chart_type == "i-d" else "T-d"
    if data_mode in {"Hourly values", "Source interval values", "Monthly points", "All observations", "Points"}:
        representation = "Points"
    elif data_mode in {"Distribution grid", "Distributive grid"}:
        representation = "Distribution grid"
    else:
        representation = "Climate contour"
    if selected_months is None:
        selected_months = list(range(1, 13))

    plot_df = df[df["month_index"].isin(selected_months)].copy() if "month_index" in df.columns else df.copy()
    plot_df.attrs.update(df.attrs)
    years_available: list[int] = []
    if isinstance(plot_df.index, pd.DatetimeIndex) and not plot_df.empty:
        years_available = sorted({int(value) for value in pd.DatetimeIndex(plot_df.index).year})
    if selected_years:
        chosen = {int(value) for value in selected_years}
        plot_df = plot_df[pd.DatetimeIndex(plot_df.index).year.isin(chosen)].copy()
        plot_df.attrs.update(df.attrs)

    if metric_layers is None:
        metric_layers = ["Relative humidity"] if show_rh_curves else []

    if chart_type == "i-d":
        x_label = "Moisture content d [g/kg dry air]"
        y_label = "Enthalpy i [kJ/kg dry air]"
        x_col = "humidity_ratio_g_kg"
        y_col = "moist_air_enthalpy_kj_kg"
        hover_base = "d: %{x:.2f} g/kg<br>i: %{y:.2f} kJ/kg"
    else:
        x_label = "Dry-bulb temperature [°C]"
        y_label = "Moisture content d [g/kg dry air]"
        x_col = "dry_bulb_temperature_c"
        y_col = "humidity_ratio_g_kg"
        hover_base = "T: %{x:.2f} °C<br>d: %{y:.2f} g/kg"

    auto_x, auto_y = psychrometric_axis_ranges([plot_df], chart_type)
    if chart_type == "T-d":
        axis_ranges = (tuple(t_range) if t_range is not None else auto_x, tuple(d_range) if d_range is not None else auto_y)
    else:
        axis_ranges = (tuple(d_range) if d_range is not None else auto_x, tuple(h_range) if h_range is not None else auto_y)

    # Reference construction lines are deliberately separate from climate-state
    # coordinates. Changing pressure_pa moves the psychrometric reference grid,
    # not the already calculated T-d / i-d climate observations.
    guide_t_range = t_range
    if guide_t_range is None and not plot_df.empty:
        t_values = pd.to_numeric(plot_df["dry_bulb_temperature_c"], errors="coerce")
        if t_values.notna().any() and float(t_values.min()) < -10.0:
            # Atlas/automatic range: extend construction lines to the cold
            # data domain as well, while retaining adaptive viewport limits.
            guide_t_range = (max(GIVONI_COLD_MIN_C, min(-10.0, float(t_values.min()) - 2.0)),
                             max(50.0, float(t_values.max()) + 2.0))
    _add_psychrometric_metric_layers(
        fig,
        chart_type,
        pressure_pa,
        guide_t_range,
        d_range,
        h_range,
        metric_layers,
    )

    compare_years = (
        year_mode == "Compare selected years"
        and isinstance(plot_df.index, pd.DatetimeIndex)
        and len({int(value) for value in pd.DatetimeIndex(plot_df.index).year}) > 1
    )

    if representation == "Climate contour":
        if compare_years:
            grouped: list[tuple[str, pd.DataFrame]] = []
            for year in sorted({int(value) for value in pd.DatetimeIndex(plot_df.index).year}):
                group = plot_df[pd.DatetimeIndex(plot_df.index).year == year].copy()
                group.attrs.update(plot_df.attrs)
                grouped.append((str(year), group))
        else:
            grouped = [("Climate zone", plot_df)]
        for index, (label, group) in enumerate(grouped):
            color = CLIMATE_COLORS[index % len(CLIMATE_COLORS)]
            add_climate_zone_traces(
                fig,
                group,
                chart_type=chart_type,
                label=label,
                color=color,
                coverage=float(zone_coverage),
                interior_style=zone_interior_style,
                axis_ranges=axis_ranges,
                show_core=bool(show_core_zone),
                core_coverage=0.50,
                additional_coverages=additional_contour_coverages,
                pressure_pa=float(pressure_pa),
                legendgroup=f"psych-zone-{label}",
            )
    elif representation == "Distribution grid":
        metric_col = None if color_mode == "Frequency" else color_metric_column
        _add_psychrometric_tile_occupancy(
            fig,
            plot_df,
            chart_type,
            pressure_pa,
            t_range,
            d_range,
            h_range,
            metric_col,
            color_metric_label,
        )
    else:
        base_cols = _unique_existing_columns([x_col, y_col, "month_index", "month_name", "hour_of_day", color_metric_column], plot_df)
        data = plot_df[base_cols].dropna(subset=[x_col, y_col]).copy()
        if compare_years:
            for index, year in enumerate(sorted({int(value) for value in pd.DatetimeIndex(data.index).year})):
                subset = data[pd.DatetimeIndex(data.index).year == year]
                if subset.empty:
                    continue
                fig.add_trace(
                    go.Scattergl(
                        x=subset[x_col],
                        y=subset[y_col],
                        mode="markers",
                        name=str(year),
                        marker=dict(size=3.6, opacity=0.34, color=CLIMATE_COLORS[index % len(CLIMATE_COLORS)]),
                        hovertemplate=f"Year: {year}<br>" + hover_base + "<extra></extra>",
                    )
                )
        elif color_mode == "Month" or color_metric_column not in data.columns:
            for month in sorted(set(selected_months)):
                subset = data[data["month_index"] == month]
                if subset.empty:
                    continue
                fig.add_trace(
                    go.Scattergl(
                        x=subset[x_col],
                        y=subset[y_col],
                        mode="markers",
                        name=MONTH_LABELS[month - 1],
                        legendgroup="months",
                        legendrank=month,
                        marker=dict(size=3.5, opacity=0.42, color=MONTH_COLORS[month - 1]),
                        customdata=np.repeat(MONTH_LABELS[month - 1], len(subset)),
                        hovertemplate="Month: %{customdata}<br>" + hover_base + "<extra></extra>",
                    )
                )
        else:
            values = pd.Series(data[color_metric_column]).to_numpy(dtype=float)
            cmin, cmax = _finite_min_max(values)
            fig.add_trace(
                go.Scattergl(
                    x=data[x_col],
                    y=data[y_col],
                    mode="markers",
                    name=color_metric_label,
                    showlegend=False,
                    marker=dict(
                        size=3.8,
                        opacity=0.58,
                        color=values,
                        colorscale=_metric_colorscale(color_metric_column),
                        cmin=cmin,
                        cmax=cmax,
                        showscale=True,
                        colorbar=dict(title=color_metric_label, orientation="h", x=0.36, y=-0.20, len=0.44, thickness=12, xanchor="center", yanchor="top"),
                    ),
                    hovertemplate=hover_base + f"<br>{color_metric_label}: %{{marker.color:.2f}}<extra></extra>",
                )
            )

    if show_comfort_zone:
        _add_givoni_milne_overlay(fig, chart_type, pressure_pa, shown_bioclimatic_zones)
    if show_heat_index_overlay:
        _add_heat_index_overlay(fig, chart_type, pressure_pa, t_range, d_range, h_range)

    fig = apply_common_layout(fig, f"Psychrometric chart ({chart_type})", x_label, y_label)
    if compare_years:
        legend_title = "Year"
    elif representation == "Climate contour":
        legend_title = "Climate data"
    elif representation == "Distribution grid":
        legend_title = "Distribution"
    else:
        legend_title = "Month" if color_mode == "Month" else "Climate data"
    # Suppress only the redundant single climate-distribution legend.
    # Preserve the independent Givoni legend and any distinct coverage traces.
    climate_legend_traces = [
        trace for trace in fig.data
        if getattr(trace, "legend", None) in (None, "legend")
        and trace.showlegend is not False
    ]
    hide_climate_legend = (
        representation == "Climate contour"
        and not compare_years
        and not show_core_zone
        and not additional_contour_coverages
        and len(climate_legend_traces) <= 1
    )
    if hide_climate_legend:
        for trace in climate_legend_traces:
            trace.showlegend = False
    fig.update_layout(
        height=750,
        autosize=True,
        hovermode="closest",
        legend=dict(
            title=dict(text=legend_title, font=dict(size=13)),
            orientation="h",
            yanchor="top",
            y=-0.12,
            xanchor="center",
            x=0.36,
            itemsizing="constant",
            font=dict(size=12),
            groupclick="toggleitem",
            traceorder="normal",
        ),
        legend2=dict(
            title=dict(text="Zones", font=dict(size=13)),
            orientation="v",
            yanchor="top",
            y=1.0,
            xanchor="left",
            x=0.755,
            itemsizing="constant",
            font=dict(size=12),
            groupclick="togglegroup",
            itemclick="toggle",
            itemdoubleclick="toggleothers",
            traceorder="normal",
        ),
        margin=dict(l=64, r=24, t=74, b=70 if hide_climate_legend else 155),
    )
    meta=dict(fig.layout.meta or {})
    meta["ige_psychrometric_cartesian"]=True
    fig.update_layout(meta=meta)
    fig.update_xaxes(domain=[0.0, 0.72], range=list(axis_ranges[0]), autorange=False,
                     constrain="domain", side="bottom", anchor="y", automargin=True)
    fig.update_yaxes(range=list(axis_ranges[1]), autorange=False, side="left",
                     anchor="x", automargin=True, title_standoff=8)
    return fig

def wind_rose_chart(
    df: pd.DataFrame,
    title: str = "Wind rose",
    *,
    speed_column: str = "wind_speed_m_s",
    direction_column: str = "wind_direction_deg",
) -> go.Figure:
    """Create a source-neutral wind rose from a paired speed/direction quantity."""
    required = [direction_column, speed_column]
    if any(column not in df.columns for column in required):
        return go.Figure().update_layout(title="No paired wind data available")
    from .aggregations import population_provenance
    from .aggregations import finite_observations
    speed = finite_observations(df[speed_column],lower=0)
    direction = finite_observations(df[direction_column],lower=0,upper=360)
    calm = speed.eq(0)
    directional = speed.gt(0) & direction.notna()
    population = population_provenance(len(df),int((calm | directional).sum()))
    population.update(calm=int(calm.sum()),directional=int(directional.sum()))
    data = pd.DataFrame({speed_column:speed,direction_column:direction}).loc[directional].copy()
    if data.empty:
        return go.Figure().update_layout(title=title,meta={"compass_polar":True,"observation_population":population})
    direction_bin = (np.round(data[direction_column] / 22.5) * 22.5) % 360
    data["direction_sector_deg"] = direction_bin
    data["speed_bin"] = pd.cut(
        data[speed_column],
        bins=[0, 1, 2, 4, 6, 8, 12, np.inf],
        labels=WIND_SPEED_LABELS,
        include_lowest=True,
    )
    rose = data.groupby(["direction_sector_deg", "speed_bin"], observed=False).size().reset_index(name="hours")
    rose["hours"] = rose["hours"].astype(float) * native_interval_hours(df)
    fig = px.bar_polar(
        rose,
        r="hours",
        theta="direction_sector_deg",
        color="speed_bin",
        title=title,
        labels={"hours": "Hours", "direction_sector_deg": "Wind direction [deg]", "speed_bin": "Speed [m/s]"},
        category_orders={"speed_bin": WIND_SPEED_LABELS},
        color_discrete_map=WIND_SPEED_COLOR_MAP,
    )
    fig.update_layout(template=PLOT_TEMPLATE, margin=dict(l=40, r=20, t=70, b=45),
                      meta={"compass_polar": True,"observation_population":population})
    return fig


def _representative_sun_day(df: pd.DataFrame, preferred_month: int = 6, preferred_day: int = 21) -> pd.DataFrame:
    """Return a representative daylight slice for sun-path annotations."""
    daylight = df[df.get("is_daylight", False)].copy()
    if daylight.empty:
        return daylight
    if {"month_index", "day"}.issubset(daylight.columns):
        preferred = daylight[(daylight["month_index"] == preferred_month) & (daylight["day"] == preferred_day)]
        if not preferred.empty:
            return preferred.sort_values("hour_of_day")
        month_only = daylight[daylight["month_index"] == preferred_month]
        if not month_only.empty:
            available_days = sorted(set(int(v) for v in month_only["day"].dropna().tolist()))
            if available_days:
                closest_day = min(available_days, key=lambda value: abs(value - preferred_day))
                return month_only[month_only["day"] == closest_day].sort_values("hour_of_day")
    # Fallback: use the day with the highest solar elevation sum.
    if {"month_index", "day", "solar_elevation_deg"}.issubset(daylight.columns):
        grouped = daylight.groupby(["month_index", "day"], dropna=False)["solar_elevation_deg"].sum()
        if not grouped.empty:
            month_value, day_value = grouped.idxmax()
            return daylight[(daylight["month_index"] == month_value) & (daylight["day"] == day_value)].sort_values("hour_of_day")
    return daylight.sort_values("hour_of_day")


def sun_path_chart(
    df: pd.DataFrame,
    title: str = "Sun path with DNI",
    invert_zenith_axis: bool = False,
    hide_zero_radiation: bool = False,
) -> go.Figure:
    """Radiation polar view with shared site-based monthly reference curves."""
    from .sun_path_views import radiation_sun_path

    return radiation_sun_path(
        df, title=title, invert_zenith_axis=invert_zenith_axis,
        hide_zero_radiation=hide_zero_radiation,
    )


def sun_position_diagram(df: pd.DataFrame, title: str = "Sun-path diagram") -> go.Figure:
    """Technical Cartesian azimuth/elevation view, restored as a distinct chart."""
    from .sun_path_views import technical_sun_path

    return technical_sun_path(df, title=title)


def orientation_bar_chart(data: pd.DataFrame, title: str) -> go.Figure:
    """Create a bar chart for annual radiation by façade orientation."""
    fig = px.bar(data, x="orientation", y="annual_kwh_m2", title=title, labels={"annual_kwh_m2": "Annual irradiation [kWh/m²]"}, color_discrete_sequence=[metric_color("global_horizontal_radiation_wh_m2")])
    fig.update_layout(template=PLOT_TEMPLATE, margin=dict(l=40, r=20, t=70, b=45))
    return fig


def matrix_heatmap(matrix: pd.DataFrame, title: str, x_label: str, y_label: str, color_label: str) -> go.Figure:
    """Create a generic matrix heatmap with domain-specific colour scales."""
    use_solar_scale = any(token in (title + " " + color_label).lower() for token in ["radiation", "irradiation", "solar", "kwh/m²", "wh/m²"])
    lo,hi=_finite_min_max(matrix.values)
    solar_bounds=dict(zmin=0.,zmax=max(1e-9,hi) if hi else 1.) if use_solar_scale and lo is not None and lo>=0. else {}
    fig = px.imshow(
        matrix,
        aspect="auto",
        color_continuous_scale=SOLAR_COLORSCALE if use_solar_scale else metric_colorscale(None),
        **solar_bounds,
        labels=dict(x=x_label, y=y_label, color=color_label),
        title=title,
    )
    fig.update_layout(template=PLOT_TEMPLATE, margin=dict(l=40, r=20, t=70, b=45))
    return fig


def _monthly_axis_values(df: pd.DataFrame) -> tuple[list, str, bool]:
    """Return adaptive monthly x values, axis label and Jan-Dec ordering flag."""
    if isinstance(df.index, pd.DatetimeIndex):
        chronological_multiyear = time_basis(df) == CHRONOLOGICAL and is_multiyear(df.index)
        return display_period_labels(df.index, "Monthly", time_basis(df)), ("Period" if chronological_multiyear else "Month"), not chronological_multiyear
    values = list(df.index)
    numeric_months = all(str(value).isdigit() and 1 <= int(value) <= 12 for value in values)
    if numeric_months:
        return [MONTH_LABELS[int(value) - 1] for value in values], "Month", True
    return [str(value) for value in values], "Period", False


def stacked_monthly_bar(df: pd.DataFrame, title: str, y_label: str = "Hours") -> go.Figure:
    """Create semantic monthly bars without folding chronological year-months."""
    series_names = [str(column) for column in df.columns]
    x_values, x_label, year_neutral = _monthly_axis_values(df)
    wide = df.copy()
    wide["__period__"] = x_values
    data = wide.reset_index(drop=True).melt(id_vars="__period__", var_name="series", value_name="value")
    color_map: dict[str, str] = {}
    for index, name in enumerate(series_names):
        inferred = semantic_color_from_text(name)
        color_map[name] = inferred if inferred != DEFAULT_METRIC_COLOR else CLIMATE_COLORS[index % len(CLIMATE_COLORS)]
    solar_tokens = ("global horizontal", "direct normal", "diffuse horizontal", "ghi", "dni", "dhi")
    solar_series = [name for name in series_names if any(token in name.lower() for token in solar_tokens)]
    is_solar_components = len(solar_series) >= 2 and any(token in title.lower() for token in ("solar", "radiation", "irradiation"))
    barmode = "group" if is_solar_components else "stack"
    fig = px.bar(data, x="__period__", y="value", color="series", title=title, barmode=barmode, category_orders={"series": series_names}, color_discrete_map=color_map)
    fig.update_layout(template=PLOT_TEMPLATE, xaxis_title=x_label, yaxis_title=y_label, barmode=barmode, margin=dict(l=40, r=20, t=70, b=45))
    if year_neutral:
        fig.update_xaxes(categoryorder="array", categoryarray=MONTH_LABELS)
    return fig


def multi_line_monthly(df: pd.DataFrame, title: str, y_label: str) -> go.Figure:
    """Create multi-line monthly charts without collapsing distinct years."""
    x_values, x_label, year_neutral = _monthly_axis_values(df)
    fig = go.Figure()
    for index, column in enumerate(df.columns):
        name = str(column)
        inferred = semantic_color_from_text(name)
        color = inferred if inferred != DEFAULT_METRIC_COLOR else CLIMATE_COLORS[index % len(CLIMATE_COLORS)]
        fig.add_trace(go.Scatter(x=x_values, y=df[column], mode="lines+markers", name=name, line=dict(color=color)))
    fig = apply_common_layout(fig, title, x_label, y_label)
    if year_neutral:
        fig.update_xaxes(categoryorder="array", categoryarray=MONTH_LABELS)
    return fig

# Detect in-process modules retained from an earlier Streamlit deployment.
from hashlib import sha256 as _runtime_sha256
from pathlib import Path as _RuntimePath
_RUNTIME_SOURCE_SHA256 = _runtime_sha256(_RuntimePath(__file__).read_bytes()).hexdigest()
