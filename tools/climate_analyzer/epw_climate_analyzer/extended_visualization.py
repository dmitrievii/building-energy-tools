"""P1 reusable climate visualizations, preserving canonical source semantics."""
from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from .aggregations import native_interval_hours, duration_curve
from .climate_model import aggregation_semantics_for
from .chart_theme import metric_color, MONTH_COLORS, rgba, SKY_CONDITION_COLORS, SUNSHINE_COLORSCALE, climate_color_map
from .temporal_filtering import CHRONOLOGICAL, time_basis
from .daylight import daily_daylight_table
from .occurrence_reference import REFERENCES, DURATION_UNITS_PER_HOUR, reference_edges

MONTHS = ("Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec")
T = "dry_bulb_temperature_c"
W_OCCURRENCE_COLUMN = "humidity_ratio_g_kg"
W_OCCURRENCE_EDGES = (3.,6.,10.,15.,20.,25.)
W_OCCURRENCE_COLORS = ("#2454A4","#368CCB","#65B8D5","#41A88B","#E4B524","#E87525","#B92F39")
W_OCCURRENCE_NOTE = ("Fixed outdoor humidity-ratio reference boundaries at 3, 6, 10, 15, 20 and 25 g/kg dry air support climate comparisons. The 3 and 10 g/kg boundaries align with the existing low- and high-moisture reference screens. Humidity ratio quantifies water-vapour mass per kilogram of dry air. Comparing outdoor and target indoor humidity ratios determines the direction and magnitude of ventilation-air moisture transfer per kilogram of dry air; multiplying the difference by dry-air mass flow gives the corresponding moisture transfer rate.")
RH_OCCURRENCE_COLUMN = "relative_humidity_pct"
RH_OCCURRENCE_EDGES = (30.,40.,60.,80.,90.,95.)
RH_OCCURRENCE_COLORS = ("#C56B26","#E6AD43","#E8DA85","#8EC9B5","#4CA6CB","#3678BC","#243B83")
RH_OCCURRENCE_NOTE = ("Fixed outdoor relative-humidity classes use boundaries at 30, 40, 60, 80, 90 and 95%. Higher classes indicate decreasing vapour-pressure deficit at the same temperature; the 95–100% class identifies air close to or at saturation. These classes characterize atmospheric moisture exposure, evaporative cooling potential and material drying conditions. Surface moisture conditions depend on surface temperature and local vapour pressure.")
DEW_POINT_COLUMN = "dew_point_temperature_c"
DEW_POINT_OCCURRENCE_EDGES = (0.,5.,10.,15.,20.,25.)
DEW_POINT_OCCURRENCE_COLORS = ("#2454A4","#368CCB","#65B8D5","#41A88B","#E4B524","#E87525","#B92F39")
DEW_POINT_OCCURRENCE_NOTE = ("Fixed outdoor moisture-reference boundaries at 0, 5, 10, 15, 20 and 25 °C support comparisons between climates. At 15 °C, outdoor air contains approximately 10.6 g water per kg dry air at standard atmospheric pressure; 15 °C is also an indoor moisture-control reference in ASHRAE 62.1-2022 for applicable cooled spaces. Increasing dew point identifies increasing water-vapour pressure and greater moisture-removal requirements for a fixed indoor target.")
P = "liquid_precipitation_depth_mm"
SNOW = "snow_depth_cm"
DEPTH_OCCURRENCE_COLUMNS = (P,SNOW)
from .chart_theme import ILLUMINANCE_COLUMNS,is_irradiation_metric,WIND_SPEED_COLUMNS,WIND_SPEED_OCCURRENCE_EDGES,WIND_SPEED_COLORS
ILLUMINANCE_OCCURRENCE_COLUMNS = ILLUMINANCE_COLUMNS
ZERO_OCCURRENCE_COLUMNS = DEPTH_OCCURRENCE_COLUMNS + ILLUMINANCE_OCCURRENCE_COLUMNS + WIND_SPEED_COLUMNS
WIND_OCCURRENCE_NOTE = ("Reference speed bands share the wind rose boundaries and upper-inclusive convention. Exact zero is separated from positive wind speeds. Negative and missing observations are excluded. These descriptive bands are not a formal Beaufort classification; daily classes refer to the selected daily statistic.")
ILLUMINANCE_OCCURRENCE_EDGES = (100.,1000.,5000.,10000.,25000.,50000.,100000.)
ILLUMINANCE_OCCURRENCE_NOTE = ("Zero lux is a separate class (no recorded illumination). Negative and missing observations are excluded. Positive boundaries are descriptive outdoor illuminance classes, not indoor lighting requirements, UDI thresholds or sky-condition classifications.")
SHORTWAVE_OCCURRENCE_EDGES = (50.,100.,200.,400.,600.,800.,1000.,1200.)
SHORTWAVE_DAILY_EDGES = (500.,1000.,2000.,4000.,6000.,8000.,10000.,12000.)
LONGWAVE_OCCURRENCE_EDGES = (200.,250.,300.,350.,400.,450.,500.)
LONGWAVE_DAILY_EDGES = (4800.,6000.,7200.,8400.,9600.,10800.,12000.)
DIFFUSE_FRACTION_EDGES = (20.,40.,60.,80.)

def radiation_occurrence_kind(column):
    if not is_irradiation_metric(column):return None
    if column.endswith("_pct"):return "fraction"
    if column.endswith(("_wh_m2","_w_m2")):
        return "longwave" if any(s in column for s in ("infrared","longwave")) else "shortwave"
    return None

def radiation_occurrence_note(column,interval_hours=1.,*,basis="Hours",daily_stat="Mean"):
    kind=radiation_occurrence_kind(column)
    if kind is None:return ""
    if kind=="fraction":
        return "Diffuse fraction classes use fixed 0–100% boundaries; values outside that range are excluded. Zero fraction is not zero irradiation. Undefined ratios remain missing."
    if column.endswith("_w_m2"):
        units="Reference classes describe irradiance in W/m²."
    elif basis=="Days" and daily_stat=="Total":
        units="Reference classes describe daily integrated irradiation in Wh/m²."
    else:
        units=f"Reference irradiance bands are converted to Wh/m² per {interval_hours:g} h native source interval; daily mean/minimum/maximum refer to those interval quantities."
    return units+" Zero recorded radiation is separate; negative and missing observations are excluded. Classes are descriptive, not normative or sky-condition classifications."

def zero_occurrence_kind(column):
    return (column in ZERO_OCCURRENCE_COLUMNS or radiation_occurrence_kind(column) is not None
            or bool(column in REFERENCES and REFERENCES[column].zero_label))

NEW_TYPES = ("Typical daily profile", "Monthly occurrence classes", "Ridgeline plot")


def hourly_capable(df):
    return (isinstance(df.index,pd.DatetimeIndex)
            and str(df.attrs.get("canonical_native_resolution","")).lower()!="monthly"
            and native_interval_hours(df)<=1.0)


def compatible_types(df,column):
    if not hourly_capable(df) or aggregation_semantics_for(column)=="circular mean" or "direction" in column:
        return []
    return list(NEW_TYPES)


def _numeric(df,column):
    return pd.to_numeric(df[column],errors="coerce").replace([np.inf,-np.inf],np.nan)


def _hourly_values(df,column):
    """One complete real clock hour; sums extensive intervals, means states."""
    if not hourly_capable(df):
        raise ValueError("Hourly or finer data are required.")
    values=_numeric(df,column).sort_index()
    if not values.index.is_unique:
        raise ValueError("Duplicate timestamps are not admitted.")
    interval=native_interval_hours(df)
    count=int(round(1/interval))
    if not np.isclose(count*interval,1.):
        raise ValueError("Source cadence must divide one hour.")
    resampled=values.resample("h")
    semantics=aggregation_semantics_for(column)
    if semantics=="sum":
        hourly=resampled.sum(min_count=1)
    elif semantics=="min":
        hourly=resampled.min()
    elif semantics=="max":
        hourly=resampled.max()
    else:
        hourly=resampled.mean()
    return hourly.where(resampled.count()==count)


def diurnal_statistics(df,column,months=range(1,13)):
    """Representative hourly profile, distribution across actual observed hours."""
    if not compatible_types(df,column):
        raise ValueError("Diurnal profiles require subdaily non-directional data.")
    h=_hourly_values(df,column)
    grouped=h.groupby([h.index.month,h.index.hour])
    table=grouped.agg(mean="mean",median="median",min="min",max="max",count="count")
    table["p05"]=grouped.quantile(.05)
    table["p95"]=grouped.quantile(.95)
    table=table.reindex(pd.MultiIndex.from_product([list(months),range(24)],names=["month","hour"]))
    return table


def diurnal_panel_rows(fig):
    """Recognize current and legacy monthly small-multiple figures."""
    meta=fig.layout.meta
    title=str(fig.layout.title.text or "").lower()
    annotations=list(fig.layout.annotations or ())
    marked=isinstance(meta,dict) and meta.get("layout_kind")=="diurnal_small_multiples"
    if not marked and "typical daily profile" not in title:return 0
    if not annotations or not all(a.text in MONTHS for a in annotations):return 0
    return (len(annotations)+2)//3


def reflow_diurnal_panels(fig,*,font_size=None):
    """Fit physical label spacing to the actual canvas, without changing data."""
    rows=diurnal_panel_rows(fig)
    if not rows:return fig
    layout=fig.layout
    annotations=list(layout.annotations)
    size=float(font_size or layout.font.size or 12)
    height=float(layout.height or max(480,rows*285))
    width=float(layout.width or 1000)
    margin=layout.margin
    top=max(float(margin.t or 0),size*(3.6 if layout.title.text else 1.7)+8)
    bottom=max(size*3.2+8,45)
    left=max(size*4.1+10,58)
    right=max(size*.8+8,18)
    plot_h=max(1,height-top-bottom)
    plot_w=max(1,width-left-right)
    gap=min(.20 if rows<=3 else .16,max(.045,(size*1.5+6)/plot_h))
    col_gap=min(.12,max(.055,(size*2.5+8)/plot_w))
    row_h=(1-(rows-1)*gap)/rows
    col_w=(1-2*col_gap)/3
    n=len(annotations)
    unit=(layout.yaxis.title.text or (layout.meta.get("unit","") if isinstance(layout.meta,dict) else ""))
    meta=dict(layout.meta) if isinstance(layout.meta,dict) else {}
    meta.update(layout_kind="diurnal_small_multiples",unit=unit)
    fig.update_layout(meta=meta,showlegend=False,margin=dict(l=left,r=right,t=top,b=bottom))
    bottom_row_start=(rows-1)*3
    title_index=bottom_row_start+min(1,n-bottom_row_start-1)
    for i,a in enumerate(annotations):
        row,col=divmod(i,3)
        y1=min(1.,max(0.,1-row*(row_h+gap)));y0=max(0.,y1-row_h)
        x0=max(0.,col*(col_w+col_gap));x1=min(1.,x0+col_w)
        suffix=str(i+1) if i else ""
        xa=getattr(layout,"xaxis"+suffix);ya=getattr(layout,"yaxis"+suffix)
        lowest=i+3>=n
        xa.update(domain=[x0,x1],showticklabels=lowest,tickangle=0,
                  tickvals=[0,6,12,18,24] if plot_w*col_w>=size*13 else [0,12,24],
                  title_text="Hour" if i==title_index else "",automargin=False)
        ya.update(domain=[y0,y1],showticklabels=col==0,title_text=unit if col==0 else "",
                  nticks=3 if row_h*plot_h<size*5 else 4,automargin=False)
        a.update(x=(x0+x1)/2,y=y1,xref="paper",yref="paper",xanchor="center",yanchor="bottom",yshift=3,font=dict(size=size))
    # Existing selected months can leave unused axes in the last row.
    for i in range(n,rows*3):
        suffix=str(i+1)
        getattr(layout,"xaxis"+suffix).visible=False
        getattr(layout,"yaxis"+suffix).visible=False
    return fig


def diurnal_figure(table,column,unit,*,representation="Overlay",centre="mean",band="P05–P95"):
    months=list(dict.fromkeys(table.index.get_level_values("month")))
    small=representation=="Small multiples"
    rows=(len(months)+2)//3 if small else 1
    fig=make_subplots(rows=rows,cols=3,shared_yaxes=True,
        subplot_titles=[MONTHS[m-1] for m in months],vertical_spacing=min(.08,.25/max(1,rows))) if small else go.Figure()
    bounds={"Min–max":("min","max"),"P05–P95":("p05","p95")}.get(band)
    for i,m in enumerate(months):
        sub=table.loc[m]; color=MONTH_COLORS[m-1] if len(months)>1 else metric_color(column)
        kw={"row":i//3+1,"col":i%3+1} if small else {}
        if bounds:
            low,high=bounds
            fig.add_trace(go.Scatter(x=list(range(24)),y=sub[low],mode="lines",line=dict(width=0),showlegend=False,hoverinfo="skip",legendgroup=str(m)),**kw)
            fig.add_trace(go.Scatter(x=list(range(24)),y=sub[high],mode="lines",line=dict(width=0),fill="tonexty",fillcolor=rgba(color,.16),showlegend=False,hoverinfo="skip",legendgroup=str(m)),**kw)
        fig.add_trace(go.Scatter(x=list(range(24)),y=sub[centre],mode="lines+markers",name=MONTHS[m-1],
            line=dict(color=color,width=2.5),marker=dict(size=4),connectgaps=False,
            legendgroup=str(m),showlegend=not small,customdata=sub["count"],
            hovertemplate="%{x}:00<br>%{y:.3g} "+unit+"<br>Observed hours: %{customdata}<extra>%{fullData.name}</extra>"),**kw)
    fig.update_xaxes(range=[0,24],tickvals=[0,6,12,18,24],title_text="Hour")
    fig.update_yaxes(title_text=unit)
    if small:
        fig.update_yaxes(matches="y")
        fig.layout.yaxis.matches=None
    fig.update_layout(template="plotly_white",title="Typical daily profile",height=max(480,rows*285) if small else 540,
                      legend=dict(orientation="h",y=-.2,groupclick="togglegroup"))
    if small:
        fig.update_layout(meta={"layout_kind":"diurnal_small_multiples","unit":unit})
        reflow_diurnal_panels(fig)
    return fig


def _complete_daily(df,column,stat):
    values=_numeric(df,column).sort_index()
    if not values.index.is_unique:
        raise ValueError("Duplicate timestamps are not admitted.")
    freq=pd.Timedelta(hours=native_interval_hours(df))
    groups=values.resample("D")
    start=groups.size().index
    # Local civil days can contain 23 or 25 physical hours.
    expected=np.array([(x+pd.DateOffset(days=1)-x)/freq for x in start])
    if stat=="Amplitude":
        out=groups.max()-groups.min()
    elif stat=="Total":
        out=groups.sum(min_count=1)
    elif stat=="Minimum":
        out=groups.min()
    elif stat=="Maximum":
        out=groups.max()
    else:
        out=groups.mean()
    return out.where(groups.count().to_numpy()==expected)


def occurrence_default_edges(values,column,*,basis="Hours",daily_stat="Mean",interval_hours=1.):
    """Readable reference classes; use displayed thresholds for actual binning."""
    v=pd.to_numeric(values,errors="coerce")
    v=v[np.isfinite(v)]
    if v.empty:return []
    if column==P:
        # Fixed descriptive depth bins, not rainfall-rate categories.
        return [1.,5.,10.,20.] if basis=="Days" and daily_stat=="Total" else [.1,1.,5.,10.]
    if column==SNOW:return [1.,5.,10.,20.,50.]
    if column in ILLUMINANCE_OCCURRENCE_COLUMNS:return list(ILLUMINANCE_OCCURRENCE_EDGES)
    if column in WIND_SPEED_COLUMNS:return list(WIND_SPEED_OCCURRENCE_EDGES)
    kind=radiation_occurrence_kind(column)
    if kind=="fraction":return list(DIFFUSE_FRACTION_EDGES)
    if kind:
        if not np.isfinite(interval_hours) or interval_hours<=0:raise ValueError("Invalid radiation source cadence.")
        if column.endswith("_wh_m2") and basis=="Days" and daily_stat=="Total":
            return list(LONGWAVE_DAILY_EDGES if kind=="longwave" else SHORTWAVE_DAILY_EDGES)
        scale=interval_hours if column.endswith("_wh_m2") else 1.
        return [float(f"{edge*scale:.10g}") for edge in (LONGWAVE_OCCURRENCE_EDGES if kind=="longwave" else SHORTWAVE_OCCURRENCE_EDGES)]
    fixed=reference_edges(column,basis=basis,daily_stat=daily_stat,interval_hours=interval_hours)
    if fixed is not None:return list(fixed)
    if column==DEW_POINT_COLUMN:return list(DEW_POINT_OCCURRENCE_EDGES)
    if column==RH_OCCURRENCE_COLUMN:return list(RH_OCCURRENCE_EDGES)
    if column==W_OCCURRENCE_COLUMN:return list(W_OCCURRENCE_EDGES)
    raw=v.quantile([.25,.5,.75]).to_numpy(dtype=float)
    if "temperature" in column:
        return sorted(set(float(x) if x!=0 else 0. for x in np.round(raw,1)))
    return sorted(set(float(f"{x:.4g}") for x in raw))


def occurrence_boundary_label(value):
    # Shortest round-trippable decimal representation. User-entered fine
    # boundaries must not be silently rounded into a different class.
    return np.format_float_positional(float(value) if value!=0 else 0.,unique=True,trim="-")


def occurrence_table(df,column,edges,*,basis="Hours",daily_stat="Mean"):
    """Disjoint value classes; missing observations do not enter denominators."""
    if not compatible_types(df,column):
        raise ValueError("Occurrence classes require subdaily non-directional data.")
    edges=list(map(float,edges))
    if not edges or not np.isfinite(edges).all() or any(b<=a for a,b in zip(edges,edges[1:])):
        raise ValueError("Class boundaries must be finite, strictly increasing numbers.")
    daily=basis=="Days"
    radiation_kind=radiation_occurrence_kind(column)
    zero_separate=zero_occurrence_kind(column)
    spec=REFERENCES.get(column)
    if spec is not None:
        lower,upper=spec.lower,spec.upper
        if column in DURATION_UNITS_PER_HOUR:
            upper=DURATION_UNITS_PER_HOUR[column]*native_interval_hours(df)
        if spec.positive or zero_separate:
            if any(e<=0 for e in edges):raise ValueError("Positive class boundaries are required.")
        if lower is not None and any(e<lower for e in edges):
            raise ValueError("Class boundaries are below the physical domain.")
        edge_upper=upper
        if column in DURATION_UNITS_PER_HOUR and daily and daily_stat=="Total":
            # Civil days may contain 25 physical hours.
            edge_upper=25.*DURATION_UNITS_PER_HOUR[column]
        if edge_upper is not None and any(e>edge_upper+1e-8 for e in edges):
            raise ValueError("Class boundaries exceed the physical domain.")
        source=df.copy(deep=False)
        numeric=_numeric(df,column)
        valid=numeric.notna()
        if spec.positive:valid &= numeric.gt(0.)
        if lower is not None:valid &= numeric.ge(lower)
        if upper is not None:valid &= numeric.le(upper+1e-8)
        source[column]=numeric.where(valid)
    elif zero_separate:
        if any(e<=0 for e in edges):
            raise ValueError("Positive class boundaries are required; zero is a separate class.")
        # Reject invalid negative observations before daily aggregation.
        source=df.copy(deep=False)
        numeric=_numeric(df,column)
        valid=numeric.ge(0)
        if radiation_kind=="fraction":
            if any(e>100 for e in edges):raise ValueError("Diffuse fraction boundaries must not exceed 100%.")
            valid &= numeric.le(100)
        source[column]=numeric.where(valid)
    elif column==W_OCCURRENCE_COLUMN:
        if any(e<=0 for e in edges):raise ValueError("Humidity ratio class boundaries must be positive.")
        source=df.copy(deep=False)
        numeric=_numeric(df,column)
        source[column]=numeric.where(numeric.ge(0.))
    elif column==RH_OCCURRENCE_COLUMN:
        if any(e<=0 or e>=100 for e in edges):raise ValueError("Relative humidity class boundaries must lie strictly between 0 and 100%.")
        source=df.copy(deep=False)
        numeric=_numeric(df,column)
        source[column]=numeric.where(numeric.between(0.,100.))
    else:source=df
    v=_complete_daily(source,column,daily_stat) if daily else _numeric(source,column)
    v=v.dropna()
    text=[occurrence_boundary_label(x) for x in edges]
    if zero_separate:
        zero=(spec.zero_label if spec is not None and spec.zero_label else
              "Dry (= 0)" if column==P else "Snow-free (= 0)" if column==SNOW else
              "No recorded illumination (= 0)" if column in ILLUMINANCE_OCCURRENCE_COLUMNS else
              "No recorded wind (= 0)" if column in WIND_SPEED_COLUMNS else
              "No diffuse fraction (= 0)" if radiation_kind=="fraction" else "No recorded radiation (= 0)")
        if column in WIND_SPEED_COLUMNS:
            labels=[zero,f"0 < x ≤ {text[0]}"]+[f"> {a} – ≤ {b}" for a,b in zip(text,text[1:])]+[f"> {text[-1]}"]
        else:
            labels=[zero,f"0 < x < {text[0]}"]+[f"{a} – < {b}" for a,b in zip(text,text[1:])]+[f"≥ {text[-1]}"]
    else:
        labels=[f"< {text[0]}"]+[f"{a} – < {b}" for a,b in zip(text,text[1:])]+[f"≥ {text[-1]}"]
    from .aggregations import population_provenance
    population = population_provenance(len(df.index.normalize().unique()) if daily else len(df),len(v))
    if v.empty:
        result = pd.DataFrame(columns=labels,dtype=float)
        result.attrs["observation_population"] = population
        return result
    if zero_separate:
        codes=np.where(v.to_numpy()==0.,0,1+np.searchsorted(edges,v.to_numpy(),side="left" if column in WIND_SPEED_COLUMNS else "right"))
        classes=pd.Series(pd.Categorical.from_codes(codes,categories=labels,ordered=True),index=v.index)
    else:
        classes=pd.cut(v,[-np.inf,*edges,np.inf],labels=labels,right=False)
    keys=v.index.strftime("%Y-%m")
    counts=pd.crosstab(keys,classes,dropna=False).reindex(columns=labels,fill_value=0)
    counts.index=pd.Index(counts.index,name="Period")
    if basis=="Percentage":
        from .aggregations import probability_mass
        counts=pd.DataFrame(100.*probability_mass(counts.to_numpy(),axis=1),index=counts.index,columns=counts.columns)
    elif basis=="Hours":
        counts=counts*native_interval_hours(df)
    if time_basis(df)!=CHRONOLOGICAL:
        counts=counts.groupby(counts.index.str[-2:]).mean()
        counts.index=[MONTHS[int(m)-1] for m in counts.index]
    counts.attrs["observation_population"]=population
    counts.attrs["probability_weighting"]="equal_observed_year_month" if time_basis(df)!=CHRONOLOGICAL else "within_chronological_month"
    counts.attrs["occurrence_column"]=column
    counts.attrs["occurrence_edges"]=tuple(edges)
    return counts


def occurrence_figure(table,unit,basis):
    fig=go.Figure()
    column=table.attrs.get("occurrence_column")
    if table.attrs.get("sky_condition_classes"):
        palette=[SKY_CONDITION_COLORS[name] for name in table.columns]
    elif column in WIND_SPEED_COLUMNS and tuple(table.attrs.get("occurrence_edges",()))==WIND_SPEED_OCCURRENCE_EDGES:
        palette=["#E5E7EB",*WIND_SPEED_COLORS]
    elif column==W_OCCURRENCE_COLUMN and tuple(table.attrs.get("occurrence_edges",()))==W_OCCURRENCE_EDGES:
        palette=list(W_OCCURRENCE_COLORS)
    elif column==RH_OCCURRENCE_COLUMN and tuple(table.attrs.get("occurrence_edges",()))==RH_OCCURRENCE_EDGES:
        palette=list(RH_OCCURRENCE_COLORS)
    elif column==DEW_POINT_COLUMN and tuple(table.attrs.get("occurrence_edges",()))==DEW_POINT_OCCURRENCE_EDGES:
        palette=list(DEW_POINT_OCCURRENCE_COLORS)
    elif column and not zero_occurrence_kind(column) and column!=T:
        from .chart_theme import metric_colorscale
        from plotly.colors import sample_colorscale
        palette=sample_colorscale(metric_colorscale(column),np.linspace(.12,.95,len(table.columns)).tolist())
    elif zero_occurrence_kind(column):
        from .chart_theme import metric_colorscale
        from plotly.colors import sample_colorscale
        n=len(table.columns)
        palette=["#E5E7EB"]+sample_colorscale(metric_colorscale(column),np.linspace(.10 if column in ILLUMINANCE_OCCURRENCE_COLUMNS or radiation_occurrence_kind(column) else .20,1.,max(1,n-1)).tolist())
    else:
        from .chart_theme import metric_colorscale
        from plotly.colors import sample_colorscale
        palette=sample_colorscale(metric_colorscale(column),np.linspace(.08,.95,len(table.columns)).tolist())
    for i,c in enumerate(table):
        color=palette[i] if table.attrs.get("sky_condition_classes") or zero_occurrence_kind(column) else palette[min(len(palette)-1,int(i*len(palette)/max(1,len(table.columns))))]
        fig.add_bar(x=table.index,y=table[c],name=(c+" "+unit).strip(),marker_color=color)
    fig.update_layout(template="plotly_white",title="Monthly occurrence classes",
                      meta={"period_aggregation":"monthly","occurrence_column":column,"occurrence_edges":list(table.attrs.get("occurrence_edges",())),"observation_population":table.attrs.get("observation_population",{}),"probability_weighting":table.attrs.get("probability_weighting")},
                      barmode="stack",xaxis_title="Month",yaxis_title="Observed "+basis.lower() if basis!="Percentage" else "Share of observed intervals [%]",legend=dict(orientation="h",y=-.2))
    if basis=="Percentage":
        fig.update_yaxes(range=[0,100])
    from .calendar_heatmap_axes import apply_monthly_axes
    return apply_monthly_axes(fig)


def probability_figure(df,column,unit,ascending=False,*,record_counts=False):
    v=duration_curve(df,column,ascending,record_counts=True) if record_counts else duration_curve(df,column,ascending)
    label="Cumulative frequency [%]" if ascending else "Exceedance frequency [%]"
    from .duration_compression import vertices,mark_trace
    drawn,contract=vertices(v,column,"probability")
    fig=go.Figure(go.Scatter(x=drawn["exceedance_fraction"]*100,y=drawn[column],mode="lines",
                               line=dict(color=metric_color(column))))
    if contract:mark_trace(fig.data[0],drawn,contract)
    fig.update_layout(template="plotly_white",title="Empirical frequency curve",xaxis_title=label,yaxis_title=unit,meta={"observation_population":v.attrs.get("observation_population",{})})
    from .duration_axes import apply_duration_axis
    apply_duration_axis(fig,100.,percentage=True)
    return fig


def daily_amplitude(df):
    if not hourly_capable(df):
        raise ValueError("Daily temperature amplitude requires subdaily observations.")
    return _complete_daily(df,T,"Amplitude")


def climate_summary_table(df):
    """Paired complete calendar-month T means and precipitation totals.

    Average equivalent *complete* year-months with equal weight; never
    interpret missing precipitation as zero or accumulate multiple Januaries.
    Published monthly frames require canonical temperature and precipitation.
    """
    if T not in df or P not in df:
        return pd.DataFrame()
    v=pd.DataFrame({T:_numeric(df,T),P:_numeric(df,P).where(_numeric(df,P)>=0)})
    v=v.sort_index()
    if not v.index.is_unique:
        raise ValueError("Duplicate timestamps are not admitted.")
    if str(df.attrs.get("canonical_native_resolution","")).lower()=="monthly":
        monthly=v.dropna()
        if monthly.index.to_period("M").duplicated().any():
            raise ValueError("Duplicate calendar months are not admitted.")
    elif hourly_capable(df):
        group=v.resample("MS")
        monthly=group.agg({T:"mean",P:"sum"})
        expected=np.asarray([(x+pd.offsets.MonthBegin(1)-x)/pd.Timedelta(hours=native_interval_hours(df)) for x in monthly.index])
        complete=group.count().eq(expected,axis=0).all(axis=1)
        monthly=monthly.loc[complete]
    else:
        return pd.DataFrame()
    if monthly.empty:
        return pd.DataFrame()
    grouped=monthly.groupby(monthly.index.month)
    out=grouped.mean().reindex(range(1,13))
    out["samples"]=grouped.size().reindex(range(1,13),fill_value=0)
    return out


def walter_precip_scale(p):
    a=np.asarray(p,dtype=float)
    return np.where(a<=100.,a/2.,50.+(a-100.)/20.)


def climate_summary_figure(table,style):
    temp=table[T].to_numpy(dtype=float);precip=table[P].to_numpy(dtype=float)
    if style=="Temperature–precipitation loop":
        fig=go.Figure(go.Scatter(x=np.r_[temp,temp[0]],y=np.r_[precip,precip[0]],
            mode="lines+markers+text",text=[*MONTHS,""],textposition="top center",connectgaps=False,
            meta={"annual_loop_closure_vertex":True},
            marker=dict(color=list(range(12))+[0],colorscale="Turbo",size=8),name="Monthly climate"))
        fig.update_layout(xaxis_title="Mean temperature [°C]",yaxis_title="Monthly precipitation [mm]")
    elif style in ("Walter–Lieth","Walter–Lieth diagram"):
        scaled=walter_precip_scale(precip)
        fig=go.Figure()
        for i,m in enumerate(MONTHS):
            if np.isfinite(temp[i]) and np.isfinite(precip[i]):
                dry=precip[i]<2*temp[i]
                fig.add_bar(x=[m],y=[abs(scaled[i]-temp[i])],base=[min(scaled[i],temp[i])],
                            width=.75,marker_color="#EAB308" if dry else "#93C5FD",opacity=.35,
                            showlegend=False,name="Dry" if dry else "Humid",hoverinfo="skip",
                            meta={"presentation_only_trace": True})
        fig.add_scatter(x=list(MONTHS),y=temp,name="Temperature",mode="lines+markers",line_color="#D55E00",connectgaps=False)
        fig.add_scatter(x=list(MONTHS),y=scaled,name="Precipitation",mode="lines+markers",line_color="#0072B2",
                        customdata=precip,meta={"export_y_from_customdata":True},
                        hovertemplate="%{x}<br>%{customdata:.1f} mm<extra></extra>",connectgaps=False)
        valid=np.r_[temp[np.isfinite(temp)],scaled[np.isfinite(scaled)],0.]
        low=min(0.,float(valid.min())-3);high=max(55.,float(valid.max())+3)
        ticks=[0,20,40,60,80,100]+list(range(300, int(max(300.,np.nanmax(precip) if np.isfinite(precip).any() else 300.))+200,200))
        fig.update_layout(xaxis_title="Month",yaxis=dict(title="Temperature [°C]",range=[low,high]),
                          yaxis2=dict(title="Precipitation [mm]",overlaying="y",side="right",range=[low,high],
                                      tickvals=walter_precip_scale(ticks),ticktext=ticks,showgrid=False))
        # A dummy invisible trace activates the explicitly coupled right axis.
        fig.add_scatter(x=[None],y=[None],yaxis="y2",showlegend=False,hoverinfo="skip",opacity=0.,
                        meta={"presentation_only_trace":True})
        fig.add_hline(y=50,line_dash="dot",line_color="#94A3B8")
        fig.update_layout(meta={"fixed_physical_axis_relationship": True})
    else:
        fig=make_subplots(specs=[[{"secondary_y":True}]])
        fig.add_bar(x=list(MONTHS),y=precip,name="Precipitation",marker_color="#0072B2",secondary_y=True)
        fig.add_scatter(x=list(MONTHS),y=temp,name="Temperature",mode="lines+markers",line_color="#D55E00",secondary_y=False)
        fig.update_yaxes(title_text="Temperature [°C]",secondary_y=False)
        fig.update_yaxes(title_text="Precipitation [mm]",rangemode="tozero",secondary_y=True)
    fig.update_layout(template="plotly_white",title=style,legend=dict(orientation="h",y=-.2))
    return fig


def climate_summary_interpretation(table, style):
    """Data-driven climate reading; no inference of unobserved months."""
    observed=table[[T,P]].dropna()
    if observed.empty:
        return "No paired monthly values are available."
    name=lambda i: MONTHS[int(i)-1]
    cold=observed[T].idxmin();warm=observed[T].idxmax()
    wet=observed[P].idxmax();dry=observed[P].idxmin()
    arid=observed[observed[P]<2*observed[T]]
    wet_count=len(observed)-len(arid)
    parts=[
        f"The represented climate ranges from {observed.loc[cold,T]:.1f} °C in {name(cold)} to {observed.loc[warm,T]:.1f} °C in {name(warm)} (monthly mean temperature range {observed[T].max()-observed[T].min():.1f} K).",
        f"Precipitation is highest in {name(wet)} ({observed.loc[wet,P]:.1f} mm) and lowest in {name(dry)} ({observed.loc[dry,P]:.1f} mm).",
    ]
    if len(observed)==12:
        parts.append(f"The sum of the twelve representative monthly precipitation totals is {observed[P].sum():.0f} mm.")
    else:
        missing=[name(i) for i in range(1,13) if i not in observed.index]
        parts.append("Coverage: "+str(len(observed))+" of 12 calendar months. The interpretation describes the represented months; additional observations are needed for "+", ".join(missing)+".")
    if len(arid):
        parts.append("Walter–Lieth climatic dryness (P < 2T) occurs during "+", ".join(name(i) for i in arid.index)+
                     f" ({len(arid)} of {len(observed)} represented months). During those months, planting and landscape water demand warrant particular assessment; rainfall harvesting and storage can help bridge dry periods.")
    else:
        parts.append(f"All {len(observed)} represented months meet the Walter–Lieth moisture criterion P ≥ 2T. Daily dry-spell analysis complements the monthly view for landscape and drainage planning.")
    if observed[T].min()<0:
        parts.append("At least one monthly mean is below freezing: freeze protection and winter drainage deserve attention. Complete-day minimum temperatures quantify frost frequency.")
    if observed.loc[warm,T]>=20:
        parts.append("The warmest monthly mean supports assessment of summer shading and ventilation; Hourly temperatures and irradiation resolve the timing of thermal exposure.")
    if observed.loc[warm,P] < observed[P].median():
        parts.append("The warmest month is drier than the median represented month, suggesting a seasonal mismatch between warmth and precipitation availability.")
    else:
        parts.append("The warmest month has precipitation at or above the median represented month; warm-period moisture and rain protection should be considered alongside summer thermal design.")
    parts.append("The empirical Walter–Lieth criterion compares monthly temperature and precipitation on the conventional P = 2T scale to identify seasonal moisture conditions.")
    return " ".join(parts)


def amplitude_figure(df,column,aggregation,label):
    """Observed within-period range; no synthetic intra-interval extrema."""
    from .temporal_filtering import CALENDAR_PROFILE, INTERANNUAL_OVERLAY, calendar_profile_slot, display_period_labels, chronological_season_start, is_multiyear
    values=_numeric(df,column).sort_index()
    single_season = aggregation=="Seasonal" and not is_multiyear(df)
    if single_season:
        grouped=values.groupby(calendar_profile_slot(values.index, aggregation), observed=True)
    elif aggregation=="Seasonal":
        grouped=values.groupby(chronological_season_start(values.index))
    else:
        rule={"Daily":"D","Weekly":"W","Monthly":"ME","Annual":"YE"}[aggregation]
        grouped=values.resample(rule)
    ranges=(grouped.max()-grouped.min()).where(grouped.count()>=2)
    fig=go.Figure()
    basis=time_basis(df)
    if single_season:
        fig.add_scatter(x=list(ranges.index),y=ranges,name=label,mode="lines+markers",line=dict(color=metric_color(column),width=2.5),marker=dict(size=7),connectgaps=False)
    elif basis==CALENDAR_PROFILE:
        slots=calendar_profile_slot(ranges.index,aggregation)
        ranges=ranges.groupby(slots,observed=True).mean()
        fig.add_scatter(x=display_period_labels(ranges.index,aggregation,basis),y=ranges,name=label,mode="lines+markers",line=dict(color=metric_color(column),width=2.5),marker=dict(size=5),connectgaps=False)
    elif basis==INTERANNUAL_OVERLAY:
        years=sorted(set(ranges.index.year))
        year_colours=climate_color_map(map(str,years))
        for year in years:
            v=ranges.loc[ranges.index.year==year]
            slots=calendar_profile_slot(v.index,aggregation)
            fig.add_scatter(x=display_period_labels(slots,aggregation,basis),y=v,mode="lines+markers",connectgaps=False,name=str(year),line_color=year_colours[str(year)])
    else:
        fig.add_scatter(x=display_period_labels(ranges.index,aggregation,basis),y=ranges,name=label,mode="lines+markers",line=dict(color=metric_color(column),width=2.5),marker=dict(size=5),connectgaps=False)
    fig.update_layout(template="plotly_white",title=f"{aggregation} amplitude · {label}",xaxis_title="Period",yaxis_title="Amplitude [K]",legend=dict(orientation="h",y=-.2))
    fig.update_yaxes(rangemode="tozero")
    from .calendar_heatmap_axes import set_period_axis_scope,apply_monthly_axes
    set_period_axis_scope(fig,df,aggregation=aggregation)
    return apply_monthly_axes(fig)


def ground_depth_heatmap(profile, *, source_frames=(), temperature_thresholds=(18.,26.)):
    from .chart_theme import temperature_coloraxis
    values=profile.to_numpy(dtype=float)
    axis=temperature_coloraxis(frames=source_frames,values=(values,),thresholds=temperature_thresholds)
    return go.Figure(go.Heatmap(x=list(profile.columns),y=profile.index,z=values,
                       coloraxis="coloraxis",
                       hovertemplate="%{x}<br>Depth %{y:g} m<br>%{z:.2f} °C<extra></extra>")).update_layout(
                       template="plotly_white",title="Calculated ground temperature by depth and month",
                       coloraxis=axis,xaxis_title="Month",yaxis=dict(title="Depth [m]",autorange="reversed"))


def daylight_envelope(index,latitude):
    table=daily_daylight_table(pd.DatetimeIndex(index),latitude)
    d=table["daylight_duration_h"]
    fig=go.Figure()
    fig.add_scatter(x=table.index,y=12-d/2,mode="lines",name="Sunrise",line_color="#D55E00")
    fig.add_scatter(x=table.index,y=12+d/2,mode="lines",name="Sunset",line_color="#0072B2",
                    fill="tonexty",fillcolor="rgba(245,158,11,.16)")
    fig.update_layout(template="plotly_white",title="Ideal sunrise–sunset envelope (local apparent solar time)",
                      xaxis_title="Date",yaxis=dict(title="Solar time [h]",range=[0,24],tickvals=[0,6,12,18,24]),
                      meta={"calendar_axis":"daily_daylight_envelope"})
    from .calendar_heatmap_axes import apply_monthly_axes
    return apply_monthly_axes(fig)


def sky_distribution(df,column="total_sky_cover_tenths"):
    # Three classes partition all valid observations on the 0–10 scale.
    clean=df.copy()
    clean[column]=_numeric(df,column).where(_numeric(df,column).between(0,10))
    table=occurrence_table(clean,column,[np.nextafter(2.,np.inf),8],basis="Hours")
    if zero_occurrence_kind(column):
        result=pd.concat([table.iloc[:,0]+table.iloc[:,1],table.iloc[:,2],table.iloc[:,3]],axis=1)
    else:result=table.copy()
    result.columns=["Clear","Intermediate","Overcast"]
    result.attrs.update(table.attrs)
    result.attrs["sky_condition_classes"]=True
    return result


def sunshine_hour_heatmap(df):
    h=_hourly_values(df,"sunshine_duration_s")
    h=h.where(h.between(0.,3600.))
    averages=(h/3600.).groupby([h.index.month,h.index.hour]).mean().unstack().reindex(index=range(1,13),columns=range(24))
    return go.Figure(go.Heatmap(x=list(range(24)),y=list(MONTHS),z=averages.to_numpy(),
                      zmin=0,zmax=1,colorscale=SUNSHINE_COLORSCALE,colorbar=dict(title="h/h"),
                      hovertemplate="%{y} %{x}:00<br>%{z:.2f} sunshine h/h<extra></extra>")).update_layout(
                      template="plotly_white",title="Mean measured sunshine duration by month and hour",
                      xaxis=dict(title="Hour",tickvals=[0,6,12,18,23]),yaxis=dict(title="Month",autorange="reversed"))
