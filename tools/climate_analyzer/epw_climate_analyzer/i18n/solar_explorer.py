"""E3C: typed radiation interpretation and presentation, independent of locale."""
import numpy as np
import pandas as pd
from .translator import tr
from .scientific import number, threshold, hours, when
from .explorer import label, calendar_label, class_label

KEYS={"global_horizontal_radiation_wh_m2":"quantity.global_horizontal_irradiation",
      "direct_normal_radiation_wh_m2":"quantity.direct_normal_irradiation",
      "diffuse_horizontal_radiation_wh_m2":"quantity.diffuse_horizontal_irradiation",
      "diffuse_radiation_fraction_pct":"solar.explorer.fraction",
      "poa_global_wh_m2":"solar.explorer.poa",
      "poa_direct_wh_m2":"solar.explorer.direct",
      "poa_sky_diffuse_wh_m2":"solar.explorer.sky",
      "poa_ground_diffuse_wh_m2":"solar.explorer.ground"}
SOLAR_COLUMNS=frozenset(KEYS)
FRACTION="diffuse_radiation_fraction_pct"

def msg(key,locale,**values):
    return tr("solar.explorer."+key,locale=locale,**values)

def quantity(column,locale):
    return tr(KEYS[column],locale=locale)

def ui_text(key,locale,english=None,**values):
    """Preserve existing English widget contracts where explicitly supplied."""
    return english if locale=="en" and english is not None else msg(key,locale,**values)

def validation_message(exc,locale,*,fraction=False,entry=False):
    """Translate explicit boundary contracts; preserve unexpected diagnostics in logs."""
    if locale=="en":return str(exc)
    if entry:return msg("boundaries_input",locale)
    mapping={
        "Class boundaries must be finite, strictly increasing numbers.":"boundaries_order",
        "Positive class boundaries are required; zero is a separate class.":"boundaries_positive",
        "Diffuse fraction boundaries must not exceed 100%.":"boundaries_fraction",
        "Diffuse fraction class boundaries must be positive, <=100 and strictly increasing.":"boundaries_fraction",
        "Daily diffuse-fraction occurrence requires subdaily GHI and DHI.":"daily_fraction_required",
        "Unique dated source observations are required.":"dated_required",
        "Duplicate timestamps are not admitted.":"dated_required",
        "Occurrence classes require subdaily non-directional data.":"unsupported",
        "No valid observations in the selected distribution scope.":"no_quantities",
        "Dated source observations are required.":"dated_required",
    }
    key=mapping.get(str(exc))
    if key:return msg(key,locale)
    import logging
    logging.getLogger(__name__).warning("Solar Explorer validation: %s",exc)
    return msg("invalid_selection",locale)

def occurrence_note(column,cadence,basis,stat,locale):
    if column==FRACTION:return msg("occ_fraction",locale)+" "+msg("zero_fraction",locale)
    key="occ_total" if basis=="Days" and stat=="Total" else "occ_interval"
    return msg(key,locale,**({} if key=="occ_total" else {"dt":threshold(cadence,locale)}))+" "+msg("zero",locale)

def source_context(df,column,locale):
    from ..solar_findings import _number,GHI,DHI
    from ..aggregations import native_interval_hours
    v=_number(df,column).dropna()
    n=lambda value:number(value,locale)
    if v.empty:return msg("empty",locale,q=quantity(column,locale))
    if column==FRACTION:
        g,d=_number(df,GHI),_number(df,DHI)
        valid=g.gt(0)&d.ge(0)&d.le(g)
        weighted=float(d[valid].sum()/g[valid].sum()*100) if valid.any() else np.nan
        return msg("fraction_stats",locale,median=n(v.median()),mean=n(v.mean()),weighted=n(weighted) if np.isfinite(weighted) else tr("solar.undefined",locale=locale))+" "+tr("solar.fraction_note",locale=locale)
    context=msg("energy",locale,q=quantity(column,locale),total=n(v.sum()/1000),count=hours(len(v),locale),maximum=n(v.max()))
    context+=" "+(msg("monthly",locale) if str(df.attrs.get("canonical_native_resolution","")).lower()=="monthly" else msg("cadence",locale,dt=threshold(native_interval_hours(df),locale)))
    if column.startswith("poa_"):
        tilt,azimuth=df.attrs.get("r223_solar_plane_angles",(90.,180.))
        return context+" "+msg("plane",locale,tilt=threshold(tilt,locale),azimuth=threshold(azimuth,locale))
    return context+" "+msg("source",locale)

def finding(df,fig,kind,column,locale,*,title="",args=()):
    from ..solar_findings import _number,_plotted
    from ..profile_interpretation import canonical_profile_kind,profile_centre
    from ..period_display import format_plotted_time,format_heatmap_cell
    from ..aggregations import heatmap_has_single_observation_cells,native_interval_hours
    args=tuple(args or ())
    title=title or str(fig.layout.title.text or "")
    kind=canonical_profile_kind(kind,title,args)
    v=_number(df,column).dropna()
    q=quantity(column,locale)
    if v.empty:return msg("empty",locale,q=q)
    n=lambda value:number(value,locale)
    unit="%" if column==FRACTION else "Wh/m²"
    parts=[]
    if kind in ("profile","percentile","time_series","native"):
        centre=profile_centre(fig,kind,title)
        if kind in ("native","time_series") and any(str(t.name or "").lower()=="observed values" for t in fig.data):centre="observed values"
        vals,x=_plotted(fig,centre)
        if vals.empty:vals,x=_plotted(fig)
        if not vals.empty:
            lo,hi=int(vals.idxmin()),int(vals.idxmax())
            at=lambda j:when(format_plotted_time(x[j],df,title=title),locale) if j<len(x) else tr("finding.profile.point",locale=locale,index=str(j+1))
            parts.append(msg("profile",locale,stat=label(centre.capitalize(),locale),low=n(vals[lo]),high=n(vals[hi]),low_at=at(lo),high_at=at(hi),unit=unit))
            if kind=="percentile":parts.append(msg("percentile",locale))
    elif kind=="heatmap":
        for trace in fig.data:
            if trace.type not in ("heatmap","contour"):continue
            z=np.asarray(trace.z,dtype=float)
            if z.ndim==2 and np.isfinite(z).any():
                pos=np.unravel_index(np.nanargmax(z),z.shape)
                parts.append(msg("heatmap",locale,value=n(z[pos]),unit=unit,at=when(format_heatmap_cell(fig,trace,pos,df),locale)))
                break
        if len(args)>=3:
            parts.append(tr("finding.profile.single_cell",locale=locale) if heatmap_has_single_observation_cells(df,args[0],args[1]) else tr("finding.profile.cell_stat",locale=locale,stat=label(str(args[2]),locale),comparison=label(str(args[1]),locale)))
    elif kind in ("duration","histogram","box","violin"):
        parts.append(msg("distribution",locale,p05=n(v.quantile(.05)),median=n(v.median()),p95=n(v.quantile(.95)),unit=unit))
        parts.append(msg("zero_fraction" if column==FRACTION else "zero",locale))
        if kind=="duration" and any(getattr(t,"name","")=="Quantiles" for t in fig.data):
            parts.append(tr("finding.profile.quantile_full",locale=locale))
    elif kind=="diurnal":
        points=[]
        for trace in fig.data:
            if getattr(trace,"customdata",None) is None:continue
            y=np.asarray(trace.y,dtype=float); x=list(trace.x)
            points.extend((float(val),str(trace.name or ""),x[j]) for j,val in enumerate(y) if j<len(x) and np.isfinite(val))
        if points:
            lo,hi=min(points,key=lambda p:p[0]),max(points,key=lambda p:p[0])
            parts.append(tr("finding.extended.diurnal",locale=locale,quantity=q,metric=label(str(args[1] if len(args)>1 else "Mean").capitalize(),locale),low_month=calendar_label(lo[1],locale),high_month=calendar_label(hi[1],locale),low_time=f"{int(lo[2]):02d}:00",high_time=f"{int(hi[2]):02d}:00",low=n(lo[0]),high=n(hi[0]),unit=unit))
    elif kind=="occurrence":
        basis=args[0] if args else "Hours"
        stat=args[1] if len(args)>1 else "Mean"
        counts=[]
        for trace in fig.data:
            vals=pd.to_numeric(pd.Series(list(trace.y)),errors="coerce").dropna()
            if len(vals):counts.append((float(vals.mean() if basis=="Percentage" else vals.sum()),str(trace.name or "")))
        if counts:parts.append(tr("finding.extended.occurrence",locale=locale,quantity=q,dominant=class_label(max(counts,key=lambda p:p[0])[1],locale)))
        parts.append(tr("finding.extended.occurrence_days",locale=locale,stat=label(stat,locale)) if basis=="Days" else tr("finding.extended.occurrence_pct" if basis=="Percentage" else "finding.extended.occurrence_hours",locale=locale))
        parts.append(occurrence_note(column,native_interval_hours(df),basis,stat,locale))
        if column==FRACTION and basis=="Days":parts.append(msg("fraction_day",locale))
    return " ".join(parts+[source_context(df,column,locale)])

ROUTES={"native":"Time series / Profile","time_series":"Time series / Profile","profile":"Time series / Profile","percentile":"Time series / Profile","heatmap":"Heat map","duration":"Duration curve","histogram":"Histogram","box":"Monthly boxplot","violin":"Monthly violin plot","diurnal":"Typical daily profile","occurrence":"Monthly occurrence classes","ridgeline":"Ridgeline plot"}

def mark_atlas(fig,column,kind,locale,args=()):
    from .explorer import mark_explorer,apply_explorer_display
    from .scientific import mark_narrative
    from ..p66_catalogue import LABELS
    opts={}
    if kind=="time_series" and len(args)>=2:opts.update(period=args[0],representation=args[1])
    if kind=="heatmap" and len(args)>=3:opts.update(period=args[0].capitalize(),comparison=args[1],statistic=args[2])
    mark_explorer(fig,locale=locale,quantity=LABELS[column],chart_type=ROUTES[kind],**opts)
    mark_narrative(fig,locale)
    return apply_explorer_display(fig)
