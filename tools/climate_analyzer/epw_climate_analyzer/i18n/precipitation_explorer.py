"""E5C2 quantity-first precipitation Explorer scientific display."""
import numpy as np
from .precipitation import msg,n,rainfall_note,duration_note,snow_note
from .scientific import hours,when
from .explorer import option_label,calendar_label,class_label
from .translator import tr
from ..precipitation_findings import _valid,_plotted,P,DURATION,SNOW

COLUMNS={P:"precip.depth",DURATION:"precip.duration_min",SNOW:"precip.snow_depth"}
PRECIP_COLUMNS=frozenset(COLUMNS)
def quantity(column,locale):return tr(COLUMNS[column],locale=locale)
def context(df,column,locale):
    return {P:rainfall_note,DURATION:duration_note,SNOW:snow_note}[column](df,locale)
def finding(df,fig,kind,column,locale,*,title="",args=()):
    from ..profile_interpretation import canonical_profile_kind,profile_centre
    from ..period_display import format_plotted_time,format_heatmap_cell
    from ..aggregations import heatmap_has_single_observation_cells
    from ..p66_catalogue import UNITS
    title=title or str(fig.layout.title.text or "")
    kind=canonical_profile_kind(kind,title,args)
    v=_valid(df,column).dropna()
    if v.empty:return msg("empty",locale)
    q=quantity(column,locale);unit=UNITS[column];parts=[]
    if str(df.attrs.get("canonical_native_resolution","")).lower()=="monthly":
        return tr("finding.temperature.monthly_native",locale=locale,quantity=q,count=hours(len(v),locale),
            low=n(v.min(),locale),high=n(v.max(),locale),unit=unit,
            low_at=calendar_label(v.idxmin().strftime("%b %Y"),locale),high_at=calendar_label(v.idxmax().strftime("%b %Y"),locale))
    if kind in ("profile","percentile","time_series","native"):
        centre=profile_centre(fig,kind,title);vals,x=_plotted(fig,centre)
        if vals.empty:vals,x=_plotted(fig)
        if len(vals):
            lo,hi=int(vals.idxmin()),int(vals.idxmax())
            at=lambda i:when(format_plotted_time(x[i],df,title=title),locale) if i<len(x) else tr("finding.profile.point",locale=locale,index=str(i+1))
            parts.append(tr("sky.generic_profile",locale=locale,quantity=q,stat=option_label(centre.capitalize(),locale),
                low=n(vals[lo],locale),high=n(vals[hi],locale),low_at=at(lo),high_at=at(hi),unit=unit))
    elif kind=="heatmap":
        for t in fig.data:
            if t.type not in ("heatmap","contour"):continue
            z=np.asarray(t.z,dtype=float)
            if z.ndim==2 and np.isfinite(z).any():
                ij=np.unravel_index(np.nanargmax(z),z.shape)
                parts.append(tr("sky.generic_heat",locale=locale,quantity=q,value=n(z[ij],locale),unit=unit,
                    at=when(format_heatmap_cell(fig,t,ij,df),locale)));break
        if len(args)>=3:parts.append(tr("finding.profile.single_cell",locale=locale) if heatmap_has_single_observation_cells(df,args[0],args[1]) else tr("finding.profile.cell_stat",locale=locale,stat=option_label(args[2],locale),comparison=option_label(args[1],locale)))
    elif kind in ("duration","histogram","box","violin"):
        parts.append(tr("sky.generic_distribution",locale=locale,quantity=q,p05=n(v.quantile(.05),locale),median=n(v.median(),locale),p95=n(v.quantile(.95),locale),unit=unit))
        if column==P:parts.append(msg("wet_note" if args and args[0]=="wet" else "all_note",locale))
        if kind=="duration" and any(t.name=="Quantiles" for t in fig.data):parts.append(tr("finding.profile.quantile_full",locale=locale))
        if column==P and args and args[0]=="wet":return " ".join(parts)
    elif kind=="diurnal":
        pts=[]
        for t in fig.data:
            if t.customdata is None:continue
            pts.extend((float(y),str(t.name),x) for x,y in zip(t.x,np.asarray(t.y,dtype=float)) if np.isfinite(y))
        if pts:
            lo=min(pts,key=lambda v:v[0]);hi=max(pts,key=lambda v:v[0])
            parts.append(tr("finding.extended.diurnal",locale=locale,quantity=q,metric=option_label(str(args[1] if len(args)>1 else "Mean").capitalize(),locale),low_month=calendar_label(lo[1],locale),high_month=calendar_label(hi[1],locale),low_time=f"{int(lo[2]):02d}:00",high_time=f"{int(hi[2]):02d}:00",low=n(lo[0],locale),high=n(hi[0],locale),unit=unit))
    elif kind=="occurrence":
        basis=args[0] if args else "Hours";stat=args[1] if len(args)>1 else "Mean";rows=[]
        for t in fig.data:
            y=np.asarray(t.y,dtype=float)
            if np.isfinite(y).any():rows.append((float(np.nanmean(y) if basis=="Percentage" else np.nansum(y)),str(t.name)))
        if rows:parts.append(tr("finding.extended.occurrence",locale=locale,quantity=q,dominant=class_label(max(rows,key=lambda a:a[0])[1],locale)))
        parts.append(tr("finding.extended.occurrence_days",locale=locale,stat=option_label(stat,locale)) if basis=="Days" else tr("finding.extended.occurrence_pct" if basis=="Percentage" else "finding.extended.occurrence_hours",locale=locale))
        if column in (P,SNOW):parts.append(msg("depth_classes",locale))
    return " ".join(parts+[context(df,column,locale)])
