"""HF3: one overlay vocabulary for prepared physical intervals and native observations.

A published reference label is not an interval boundary. Native fields retain
their code, statistic, unit and labels, and cannot be resampled by an interval
operator. Physical series reuse the established canonical overlay engine.
"""
from dataclasses import replace
import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from . import timeseries as ts
from .analysis_clock import add_calendar_columns
from .chart_theme import metric_color
from .measured_variable_table import field_row, name, stat
from .measured_parameter_order import physical_key
from .temporal_filtering import CHRONOLOGICAL, with_time_basis

PREFIX = "native:"

class CategoricalAxesError(ValueError):
    pass

def _numeric(series):
    v = pd.to_numeric(series, errors="coerce").astype(float)
    return v.where(np.isfinite(v))

def _values(field):
    return field.values.astype("string") if field.statistic == "category" else _numeric(field.values)

def standard_variables(frame, variables):
    return {label: (column, unit) for label, (column, unit) in variables.items()
            if column in frame and _numeric(frame[column]).notna().any()}

def reference_specs(dataset, fields, locale):
    result = {}
    for key, field in sorted(fields.items(), key=lambda item: physical_key(field_row(dataset, item[1]))):
        if not _values(field).notna().any():
            continue
        row = field_row(dataset, field)
        label = f"{name(row, locale)} [{field.unit}] · {stat(row, locale)} · {field.code}"
        identity = PREFIX + str(key)
        result[identity] = (label, identity, field.unit, field)
    return result

def resolution_label(value, reference, state, label):
    if reference is None or value != "Native":
        return label(value)
    from .native_calendar_ui import label as calendar_label
    # The control displays the actual source cadence, not a second mode.
    # Native remains the internal enum; only the presentation changes.
    return calendar_label(state, reference[3].resolution)

def _union(a, b):
    if len(a) == 0:
        return b
    if len(b) == 0 or a.equals(b):
        return a
    if (a.tz is None) != (b.tz is None):
        raise ValueError("Cannot align timezone-aware and timezone-naive source timestamps")
    if a.tz is not None:
        a, b = a.tz_convert("UTC"), b.tz_convert("UTC")
    return a.union(b).sort_values()

def observation_index(frame, fields, variables):
    """Union of actual labels, trimmed to the observed envelope of all fields."""
    idx = pd.DatetimeIndex([])
    first, last = [], []
    def add(values):
        nonlocal idx
        v = values.dropna()
        if v.empty:
            return
        idx = _union(idx, pd.DatetimeIndex(values.index))
        first.append(v.index.min())
        last.append(v.index.max())
    for col in dict.fromkeys(c for c, _ in standard_variables(frame, variables).values()):
        add(_numeric(frame[col]))
    for field in fields.values():
        add(_values(field))
    if not first:
        return idx
    return idx[(idx >= min(first)) & (idx <= max(last))].sort_values()

def reference_resolution(dataset, fields):
    """Normalize source metadata before granting canonical filter controls.

    MeteoSwiss publishes t/h/d/m/y, while the shared filter policy consumes
    10min/hourly/daily/monthly/annual. A calendar alias must never unlock
    sub-day widgets. Field identities remain the independent cross-check.
    """
    aliases={"t":"10min","h":"hourly","d":"daily","m":"monthly","y":"annual"}
    attrs=dataset.data.attrs
    declared=attrs.get("r235_provider_binding",{}).get("resolution") or attrs.get("canonical_native_resolution")
    declared=aliases.get(declared,declared)
    actual={f.resolution for f in fields.values()}
    admitted={"10min","hourly","daily","monthly","annual"}
    if declared in admitted:
        if actual and actual!={declared}:
            raise ValueError("Native field cadence differs from the active dataset")
        return declared
    if len(actual)==1 and actual<=admitted:
        return next(iter(actual))
    if actual:
        raise ValueError("No unique admitted native dataset cadence")
    return None

def filter_anchor(frame, fields, variables, resolution):
    idx = observation_index(frame, fields, variables)
    anchor = pd.DataFrame({"_overlay_filter_coordinate": np.ones(len(idx), dtype=np.int8)}, index=idx)
    # This is only a coordinate index, never a physical series or an export.
    # Reference modes intentionally use chronological labels.
    anchor.attrs["r237_reference_resolution"] = resolution or "hourly"
    # This coordinate-only frame is consumed by sidebar_filters, not science.
    # The filter uses only month_index, hour_of_day and the datetime index.
    anchor["month_index"]=idx.month
    anchor["hour_of_day"]=idx.hour
    return anchor

def restrict(frame, fields, labels):
    """Apply the one global label selection without joining or filling values."""
    frame = frame.loc[frame.index.isin(labels)].copy()
    frame = with_time_basis(frame, CHRONOLOGICAL, copy=False)
    result = {}
    for key, field in fields.items():
        values = field.values.loc[field.values.index.isin(labels)]
        if not _values(replace(field, values=values, bounds=None)).notna().any():
            continue
        bounds = None if field.bounds is None else field.bounds.loc[values.index]
        result[key] = replace(field, values=values, bounds=bounds)
    return frame, result

def _next_label(stamp, resolution):
    offsets = {"10min": pd.Timedelta(minutes=10), "hourly": pd.Timedelta(hours=1),
               "daily": pd.DateOffset(days=1), "monthly": pd.DateOffset(months=1),
               "annual": pd.DateOffset(years=1)}
    if resolution not in offsets:
        return None
    return stamp + offsets[resolution]

def _native_table(field, spec, start, end):
    if spec.resolution != "Native":
        raise ValueError("Published reference records do not admit interval resampling")
    if spec.unit != field.unit:
        raise ValueError("Native field unit mismatch")
    v = _values(field).sort_index()
    v = v.loc[(v.index >= start) & (v.index < end)]
    table = pd.DataFrame({"timestamp": v.index, "value": v.to_numpy()})
    table["series"] = spec.label
    table["variable"] = field.quantity
    table["source_code"] = field.code
    table["unit"] = field.unit
    table["resolution"] = field.resolution
    table["aggregation"] = field.statistic
    table["time_kind"] = "reference_label"
    table["source_reference"] = field.reference
    return table

def _native_trace(field, spec, table):
    x, y = [], []
    previous = None
    category = field.statistic == "category"
    circular = "direction" in field.quantity or field.statistic in ("direction", "paired_max_direction")
    idx=pd.DatetimeIndex(table.timestamp)
    # Large fixed-cadence traces: vectorized gap detection and native arrays.
    # Preserve exact timezone labels, missing records and explicit gap breaks.
    # Calendar offsets and sub-microsecond timestamps keep the old exact path.
    minutes={"10min":10,"hourly":60}.get(field.resolution)
    if len(table)>4096 and minutes is not None and not category and not idx.nanosecond.any():
        gap=np.zeros(len(idx),dtype=bool)
        gap[1:]=(idx[1:]-idx[:-1])>pd.Timedelta(minutes=minutes)
        positions=np.arange(len(idx),dtype=np.int64)+np.cumsum(gap)
        n=len(idx)+int(gap.sum())
        x=np.empty(n,dtype=object);x.fill(None)
        x[positions]=idx.to_pydatetime()
        y=np.full(n,np.nan,dtype=float)
        y[positions]=table.value.to_numpy(dtype=float,na_value=np.nan)
    else:
        for row in table.itertuples(index=False):
            expected = _next_label(previous, field.resolution) if previous is not None else None
            if previous is not None and (expected is None or row.timestamp > expected):
                x.append(None); y.append(None)
            x.append(row.timestamp)
            y.append(None if pd.isna(row.value) else str(row.value) if category else float(row.value))
            previous = row.timestamp
    dash, width, opacity = ts._validate_style(spec)
    color = spec.color or metric_color(field.quantity)
    mode = "markers" if category or circular else ("lines+markers" if len(table) <= 300 else "lines")
    return go.Scatter(x=x, y=y, mode=mode, name=spec.label + " · Native",
        line={"color": color, "dash": dash, "width": width}, marker={"color": color, "size": 5},
        opacity=opacity, connectgaps=False,
        meta={"ige_time_kind":"reference_label","source_code":field.code,
              "variable":field.quantity,"unit":field.unit,"resolution":field.resolution,
              "aggregation":field.statistic},
        hovertemplate="%{x}<br>%{y} " + field.unit + "<extra>%{fullData.name}</extra>")

def build(frame, specs, fields, display, *, viewport=None):
    """One chart with independent series, shared time axis and exact units.

    Native series use reference points only. Prepared physical series retain
    canonical interval aggregation. No join, forward fill, common cadence
    reconstruction, or inferred physical interval is performed.
    """
    if not specs:
        raise ValueError("At least one series is required")
    from .measured_memory import checkpoint,overlay_bytes
    if viewport is not None:
        return _build_viewport(specs,fields,display,viewport),[]
    point_count=sum(len(fields[s.column[len(PREFIX):]].values) if s.column.startswith(PREFIX) and s.column[len(PREFIX):] in fields else len(frame) for s in specs)
    checkpoint("Overlay construction",overlay_bytes(point_count))
    if display not in ("Overlaid axes", "Multi-panel meteogram"):
        raise ValueError("Unknown overlay display")
    native = {PREFIX + str(key): field for key, field in fields.items()}
    multi = display == "Multi-panel meteogram"
    if not multi and any(native[s.column].statistic == "category" for s in specs if s.column in native):
        raise CategoricalAxesError("Categorical observations require individual panels")
    units = list(dict.fromkeys(s.unit for s in specs))
    if not multi and len(units) > 2:
        raise ValueError("An overlay may contain at most two distinct units.")
    first, last, stops = [], [], []
    for spec in specs:
        if spec.column in native:
            f = native[spec.column]
            if spec.resolution != "Native":
                raise ValueError("Published reference records do not admit interval resampling")
            v = _values(f).dropna()
            if not v.empty:
                first.append(v.index.min()); last.append(v.index.max())
                stops.append(v.index.max() + pd.Timedelta(nanoseconds=1))
        else:
            if spec.column not in frame:
                raise KeyError(spec.column)
            v = _numeric(frame[spec.column]).dropna()
            if not v.empty:
                minutes, calendar = ts._validate_resolution(frame, spec.resolution)
                first.append(v.index.min()); last.append(v.index.max())
                stops.append(ts._interval_end(v.index.max(), "Native", minutes, native_calendar=calendar))
    if not first:
        raise ValueError("No valid selected observations")
    start, end = min(first), max(stops)
    # A one-point chart needs a visible viewport; this padding never enters
    # the exported record or claims a duration for that source observation.
    axis_start, axis_end = start, end
    if max(last) == start and end-start < pd.Timedelta(minutes=1):
        axis_start, axis_end = start-pd.Timedelta(minutes=1), start+pd.Timedelta(minutes=1)
    if multi:
        fig = make_subplots(rows=len(specs), cols=1, shared_xaxes=True,
            vertical_spacing=min(.065,.4/max(1,len(specs))),
            subplot_titles=[s.label+" · "+s.resolution for s in specs])
    else:
        fig = go.Figure()
    tables=[]
    for i, spec in enumerate(specs, 1):
        if spec.column in native:
            field = native[spec.column]
            # Export selected source records even if the display trims empty
            # edges. No fabricated rows or interval bounds for references.
            full = _native_table(field, spec, field.values.index.min(),
                                 field.values.index.max()+pd.Timedelta(nanoseconds=1))
            table = full.loc[(full.timestamp >= start) & (full.timestamp < end)]
            traces = [_native_trace(field, spec, table)]
            categorical = field.statistic == "category"
            tables.append(full)
        else:
            individual, data = ts.build_overlay_figure(frame, [spec], start, end)
            traces = list(individual.data)
            categorical = False
            table=data[0].copy()
            table["timestamp"]=table["interval_start"]
            table["source_code"]=spec.column
            table["time_kind"]="physical_interval"
            table["source_reference"]="Canonical analysis frame"
            tables.append(table)
        for trace in traces:
            if multi:
                fig.add_trace(trace, row=i, col=1)
            else:
                trace.update(yaxis="y" if spec.unit == units[0] else "y2")
                fig.add_trace(trace)
        if multi:
            fig.update_yaxes(title_text=spec.unit, type="category" if categorical else "linear", row=i, col=1)
            fig.update_xaxes(type="date", range=[axis_start,axis_end], row=i, col=1)
    if multi:
        fig.update_layout(title="Climate meteogram",height=max(460,240*len(specs)))
    else:
        fig.update_layout(title="Climate time-series overlay",
            xaxis={"title":"Time","type":"date","range":[axis_start,axis_end]},
            yaxis={"title":units[0]}, margin={"r":70 if len(units)==2 else 30})
        if len(units)==2:
            fig.update_layout(yaxis2={"title":units[1],"overlaying":"y","side":"right","showgrid":False})
    fig.update_layout(meta={"ige_overlay_contract":"R243C-reference-overlay-v1","display":display},
        template="plotly_white",hovermode="closest",
        legend={"orientation":"h","yanchor":"bottom","y":1.02,"xanchor":"left","x":0.0})
    return fig,tables

def export_table(tables):
    """Tidy canonical filtered export with explicit reference/interval identity."""
    from .measured_memory import checkpoint
    checkpoint("Overlay export table",16*1024**2+sum(len(t)*(32+16*len(t.columns)) for t in tables))
    result = pd.concat(tables, ignore_index=True, sort=False)
    return result.set_index("timestamp")

def _build_viewport(specs,fields,display,viewport):
    """Display-only route, no full tidy table or physical resampling."""
    from .chronological_lod import supports_overlay,coordinates
    if not supports_overlay(specs,fields,display):
        raise ValueError("Viewport route requires qualified chronological scalar reference series")
    units=list(dict.fromkeys(s.unit for s in specs))
    if len(units)>2:raise ValueError("An overlay may contain at most two distinct units.")
    fig=go.Figure()
    for spec in specs:
        field=fields[spec.column[len(PREFIX):]]
        if spec.unit!=field.unit:raise ValueError("Native field unit mismatch")
        x,y,receipt=coordinates(field.values,field.resolution,viewport)
        dash,width,opacity=ts._validate_style(spec)
        color=spec.color or metric_color(field.quantity)
        fig.add_trace(go.Scatter(x=x,y=y,mode="lines+markers" if receipt["mode"]=="extrema" or receipt["source_rows"]<=300 else "lines",
            name=spec.label+" · Native",line={"color":color,"dash":dash,"width":width},marker={"color":color,"size":3},
            yaxis="y" if spec.unit==units[0] else "y2",opacity=opacity,connectgaps=False,
            meta={"ige_time_kind":"reference_label","source_code":field.code,"variable":field.quantity,
                  "unit":field.unit,"resolution":field.resolution,"aggregation":field.statistic,"r247c_lod":receipt},
            hovertemplate="%{x}<br>%{y} "+field.unit+"<extra>%{fullData.name}</extra>"))
    end=viewport.end
    if end-viewport.start<pd.Timedelta(minutes=1):end=viewport.start+pd.Timedelta(minutes=1)
    fig.update_layout(title="Climate time-series overlay",template="plotly_white",hovermode="closest",
        xaxis={"title":"Time","type":"date","range":[viewport.start,end]},
        yaxis={"title":units[0]},margin={"r":70 if len(units)==2 else 30},
        legend={"orientation":"h","yanchor":"bottom","y":1.02,"xanchor":"left","x":0.0},
        meta={"ige_overlay_contract":"R243C-reference-overlay-v1","display":display,"r247c_lod":True})
    if len(units)==2:fig.update_layout(yaxis2={"title":units[1],"overlaying":"y","side":"right","showgrid":False})
    return fig

def exact_native_export(specs,fields):
    """Original filtered export materialized only on explicit request."""
    from .measured_memory import checkpoint
    checkpoint("Chronological exact native export",16*1024**2+sum(len(fields[s.column[len(PREFIX):]].values)*240 for s in specs))
    tables=[]
    for spec in specs:
        field=fields[spec.column[len(PREFIX):]]
        tables.append(_native_table(field,spec,field.values.index.min(),field.values.index.max()+pd.Timedelta(nanoseconds=1)))
    return export_table(tables)
