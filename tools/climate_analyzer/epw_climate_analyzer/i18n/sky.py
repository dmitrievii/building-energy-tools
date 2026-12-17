"""E4 typed, display-only sky/daylight localization and scientific narratives."""
import numpy as np
import pandas as pd
from .translator import tr
from .explorer import option_label,calendar_label,ATMOSPHERIC_COLUMNS
from .scientific import number,threshold,hours,when
from .formatting import format_number,format_date
from .temperature_specific import mark_specific
from .solar_final import hover
from ..sky_findings import TOTAL,OPAQUE,SUN,GLOBAL,DIRECT,DIFFUSE,GHI,_numeric,_plotted
from ..aggregations import native_interval_hours
from ..daylight import daily_daylight_table,monthly_daylight_sunshine_summary
COLUMNS={TOTAL:"sky.total_cover",OPAQUE:"sky.opaque_cover",SUN:"sky.sunshine",GLOBAL:"quantity.illuminance",DIRECT:"sky.direct_lux",DIFFUSE:"sky.diffuse_lux"}
SKY_COLUMNS=frozenset(COLUMNS)
LABELS={
"Sky cover and daylight":"heading","Sky and daylight explorer":"explorer","Clear and overcast hours":"clear_overcast","Daylight scatter":"scatter","Sky cover × exterior illuminance":"joint","Outdoor illuminance availability":"availability",
"Astronomical daylight duration":"daylight","Measured sunshine duration":"sunshine","Sunshine duration":"sunshine","Relative sunshine duration":"relative","Total sky cover":"total_cover","Opaque sky cover":"opaque_cover",
"Direct normal illuminance":"direct_lux","Diffuse horizontal illuminance":"diffuse_lux","View":"view","Daily series":"daily","Monthly daylight and sunshine":"monthly","Sunrise–sunset envelope":"envelope","Sunrise":"sunrise","Sunset":"sunset","Solar time [h]":"solar_time","Daylight duration [h]":"daylight_axis","Astronomical daylight":"daylight_series","Measured sunshine":"sunshine_series","Mean duration per represented day [h]":"mean_duration","Sunshine chart":"sunshine_chart","Month-hour availability":"month_hour","Sky condition chart":"condition_chart","Monthly sky-condition distribution":"distribution","Threshold hours":"threshold_hours","Sky-cover quantity":"cover_quantity","Condition":"condition","Clear sky cover <= 2":"clear_threshold","Overcast sky cover >= 8":"overcast_threshold","Illuminance > 10000 lux":"lux_threshold","Clear":"clear","Intermediate":"intermediate","Overcast":"overcast","Clear 0–2 tenths":"clear_class","Intermediate >2–<8":"intermediate_class","Overcast 8–10 tenths":"overcast_class","Exterior horizontal illuminance [lux]":"exterior_threshold","Total sky cover [tenths]":"cover_axis","tenths":"tenths","Illuminance quantity":"lux_quantity","Global horizontal":"global_short","Diffuse horizontal":"diffuse_short","Direct normal":"direct_short","Availability threshold [lux]":"availability_threshold","Availability hours":"availability_hours","Availability percentage":"availability_pct","Below threshold":"below","At or above threshold":"above","daylight_duration_h":"daylight_axis","relative_sunshine_pct":"ratio_axis","month_index":"month_hour","total_sky_cover_tenths":"cover_axis"}
def msg(key,locale,**values):return tr("sky."+key,locale=locale,**values)
def quantity(column,locale):return tr(COLUMNS[column],locale=locale)
def label(value,locale):
    if locale=="en":return value
    if value in LABELS:return msg(LABELS[value],locale)
    if value=="Quantity":return tr("solar.final.quantity",locale=locale)
    if value in ("Period totals","Cumulative annual profile"):return tr("solar.final."+("period_totals" if value=="Period totals" else "cumulative"),locale=locale)
    return option_label(value,locale)
def n(value,locale,d=1):return format_number(float(value),locale=locale,decimals=d,grouping=True)
def mon(value,locale):return tr(f"calendar.month_{int(value)}_long",locale=locale) if isinstance(value,(int,np.integer)) else calendar_label(str(value),locale)
def valid_values(df,column):
    if column==SUN and str(df.attrs.get("canonical_native_resolution","")).lower()=="monthly":
        v=pd.to_numeric(df[column],errors="coerce")
        return v.where(np.isfinite(v)&v.ge(0))
    return _numeric(df,column)
def context(df,column,locale,*,latitude=None,kind="",limit=10000.,strict=False):
    dt=native_interval_hours(df)
    if str(df.attrs.get("canonical_native_resolution","")).lower()=="monthly" and kind not in ("daylight","relative_sunshine"):return msg("monthly_context",locale)
    if kind=="daylight":
        if latitude is None:return msg("empty",locale)
        t=daily_daylight_table(df.index,float(latitude))
        if t.empty:return msg("empty",locale)
        v=t.daylight_duration_h;span=v.max()-v.min()
        return msg("daylight_note",locale,low=n(v.min(),locale,2),high=n(v.max(),locale,2),span=n(span,locale,2),low_date=format_date(v.idxmin(),locale=locale,include_year=False),high_date=format_date(v.idxmax(),locale=locale,include_year=False))+" "+msg("daylight_large" if span>=3 else "daylight_small",locale)
    if kind=="relative_sunshine":
        if latitude is None:return msg("ratio_missing",locale)
        t=monthly_daylight_sunshine_summary(df,float(latitude))
        if "relative_sunshine_pct" not in t:return msg("ratio_missing",locale)
        t=t.loc[np.isfinite(t.relative_sunshine_pct)&t.sunshine_days.notna()]
        if t.empty or t.observed_daylight_h.sum()<=0:return msg("ratio_missing",locale)
        hi=t.loc[t.relative_sunshine_pct.idxmax()];lo=t.loc[t.relative_sunshine_pct.idxmin()]
        sun=t.total_sunshine_h.sum();day=t.observed_daylight_h.sum()
        return msg("ratio_note",locale,days=hours(t.sunshine_days.sum(),locale),share=n(100*sun/day,locale),sun=n(sun,locale),day=n(day,locale),high_month=mon(hi.month,locale),low_month=mon(lo.month,locale),high=n(hi.relative_sunshine_pct,locale),low=n(lo.relative_sunshine_pct,locale))
    v=valid_values(df,column);valid=v.dropna()
    if valid.empty:return msg("empty",locale)
    if column==SUN:
        text=msg("sunshine_note",locale,total=n(valid.sum()/3600,locale),count=hours(len(valid),locale),positive=hours(v.gt(0).sum()*dt,locale))
        if kind=="sunshine_heatmap":
            g=(v/3600).groupby([v.index.month,v.index.hour]).mean().dropna()
            if len(g):
                m,h=g.idxmax();text+=" "+msg("sunshine_peak",locale,month=mon(m,locale),time=f"{h:02d}:00",value=n(g.max(),locale,2))
        return text
    if column in (TOTAL,OPAQUE):
        c=int(valid.le(2).sum());o=int(valid.ge(8).sum());m=len(valid)-c-o
        text=msg("cover_note",locale,quantity=quantity(column,locale),clear=hours(c*dt,locale),middle=hours(m*dt,locale),overcast=hours(o*dt,locale),cp=n(100*c/len(valid),locale),mp=n(100*m/len(valid),locale),op=n(100*o/len(valid),locale))
        g=valid.ge(8).groupby(valid.index.month).mean()
        if len(g):text+=" "+msg("cover_peak",locale,month=mon(g.idxmax(),locale),share=n(100*g.max(),locale))
        if column==OPAQUE:
            total=_numeric(df,TOTAL);paired=v.notna()&total.notna();bad=paired&(v>total+1e-9)
            if bad.any():text+=" "+msg("cover_conflict",locale,count=hours(bad.sum(),locale),share=n(100*bad.sum()/paired.sum(),locale))
        return text
    count=int((valid.gt(limit) if strict else valid.ge(limit)).sum())
    return msg("lux_note",locale,quantity=quantity(column,locale),operator=">" if strict else "≥",threshold=threshold(limit,locale),duration=hours(count*dt,locale),share=n(100*count/len(valid),locale),count=hours(len(valid),locale))

def joint_note(df,limit,locale):
    s=_numeric(df,TOTAL);v=_numeric(df,GLOBAL);paired=s.notna()&v.notna()
    if not paired.any():return msg("empty",locale)
    bright=paired&v.ge(limit);dt=native_interval_hours(df)
    return msg("joint_note",locale,threshold=threshold(limit,locale),overcast=hours((bright&s.ge(8)).sum()*dt,locale),clear=hours((bright&s.le(2)).sum()*dt,locale))
def scatter_note(df,locale):
    s=_numeric(df,TOTAL);v=_numeric(df,GHI)/native_interval_hours(df);paired=s.notna()&v.gt(0)
    if not paired.any():return msg("empty",locale)
    parts=[]
    for mask,key in ((s.le(2),"clear"),(s.ge(8),"overcast")):
        values=v[paired&mask]
        if len(values):parts.append(msg("scatter_class",locale,condition=msg(key,locale),value=n(values.mean(),locale),count=hours(len(values),locale)))
    return msg("scatter_note",locale,count=hours(paired.sum(),locale),detail=" ".join(parts))

def finding(df,fig,kind,column,locale,*,title="",args=()):
    from ..profile_interpretation import profile_centre
    from ..period_display import format_plotted_time,format_heatmap_cell
    from ..aggregations import heatmap_has_single_observation_cells
    from ..p66_catalogue import UNITS
    v=valid_values(df,column).dropna()
    if v.empty:return msg("empty",locale)
    atmospheric=column in ATMOSPHERIC_COLUMNS
    if atmospheric:
        _,unit,key=ATMOSPHERIC_COLUMNS[column]
        q=tr(key,locale=locale)
    else:
        q=quantity(column,locale);unit=UNITS[column]
    unit=label(unit,locale)
    if str(df.attrs.get("canonical_native_resolution","")).lower()=="monthly":
        return tr("finding.temperature.monthly_native",locale=locale,quantity=q,count=str(len(v)),low=n(v.min(),locale),high=n(v.max(),locale),unit=unit,low_at=calendar_label(pd.Timestamp(v.idxmin()).strftime("%b %Y"),locale),high_at=calendar_label(pd.Timestamp(v.idxmax()).strftime("%b %Y"),locale))+("" if atmospheric else " "+msg("monthly_context",locale))
    parts=[]
    if kind in ("profile","percentile","time_series","native"):
        centre=profile_centre(fig,kind,title)
        if kind in ("native","time_series") and any(str(t.name or "").lower()=="observed values" for t in fig.data):centre="observed values"
        vals,x=_plotted(fig,centre)
        if vals.empty:vals,x=_plotted(fig)
        if len(vals):
            lo,hi=int(vals.idxmin()),int(vals.idxmax())
            at=lambda i:when(format_plotted_time(x[i],df,title=title),locale) if i<len(x) else tr("finding.profile.point",locale=locale,index=str(i+1))
            parts.append(msg("generic_profile",locale,quantity=q,stat=label(centre.capitalize(),locale),low=n(vals[lo],locale),high=n(vals[hi],locale),low_at=at(lo),high_at=at(hi),unit=unit))
    elif kind=="heatmap":
        for t in fig.data:
            if t.type not in ("heatmap","contour"):continue
            z=np.asarray(t.z,dtype=float)
            if z.ndim==2 and np.isfinite(z).any():
                ij=np.unravel_index(np.nanargmax(z),z.shape)
                parts.append(msg("generic_heat",locale,quantity=q,value=n(z[ij],locale),unit=unit,at=when(format_heatmap_cell(fig,t,ij,df),locale)));break
        if len(args)>=3:parts.append(tr("finding.profile.single_cell",locale=locale) if heatmap_has_single_observation_cells(df,args[0],args[1]) else tr("finding.profile.cell_stat",locale=locale,stat=label(args[2],locale),comparison=label(args[1],locale)))
    elif kind in ("duration","histogram","box","violin"):
        parts.append(msg("generic_distribution",locale,quantity=q,p05=n(v.quantile(.05),locale),median=n(v.median(),locale),p95=n(v.quantile(.95),locale),unit=unit))
        if kind=="duration" and any(t.name=="Quantiles" for t in fig.data):parts.append(tr("finding.profile.quantile_full",locale=locale))
    elif kind=="diurnal":
        pts=[]
        for t in fig.data:
            if t.customdata is None:continue
            pts.extend((float(y),str(t.name),x) for x,y in zip(t.x,np.asarray(t.y,dtype=float)) if np.isfinite(y))
        if pts:
            lo=min(pts,key=lambda v:v[0]);hi=max(pts,key=lambda v:v[0])
            parts.append(tr("finding.extended.diurnal",locale=locale,quantity=q,metric=label(str(args[1] if len(args)>1 else "Mean").capitalize(),locale),low_month=calendar_label(lo[1],locale),high_month=calendar_label(hi[1],locale),low_time=f"{int(lo[2]):02d}:00",high_time=f"{int(hi[2]):02d}:00",low=n(lo[0],locale),high=n(hi[0],locale),unit=unit))
    elif kind=="occurrence":
        basis=args[0] if args else "Hours";stat=args[1] if len(args)>1 else "Mean"
        from .explorer import class_label
        rows=[]
        for t in fig.data:
            y=np.asarray(t.y,dtype=float)
            if np.isfinite(y).any():rows.append((float(np.nanmean(y) if basis=="Percentage" else np.nansum(y)),str(t.name)))
        if rows:parts.append(tr("finding.extended.occurrence",locale=locale,quantity=q,dominant=class_label(max(rows,key=lambda a:a[0])[1],locale)))
        parts.append(tr("finding.extended.occurrence_days",locale=locale,stat=label(stat,locale)) if basis=="Days" else tr("finding.extended.occurrence_pct" if basis=="Percentage" else "finding.extended.occurrence_hours",locale=locale))
        if not atmospheric:
            parts.append(msg("cover_classes" if column in (TOTAL,OPAQUE) else "sunshine_classes" if column==SUN else "illuminance_classes",locale))
    if atmospheric:
        # Do not impose illuminance thresholds on radiation, visibility or other fields.
        if kind not in ("duration","histogram","box","violin"):
            parts.append(msg("generic_distribution",locale,quantity=q,p05=n(v.quantile(.05),locale),median=n(v.median(),locale),p95=n(v.quantile(.95),locale),unit=unit))
        parts.append(tr("source_parity.atmosphere_summary",locale=locale,quantity=q,count=hours(len(v),locale),mean=n(v.mean(),locale),low=n(v.min(),locale),high=n(v.max(),locale),unit=unit))
        return " ".join(parts)
    return " ".join(parts+[context(df,column,locale)])

def display(fig,locale,key,*,values=None,extra_labels=None,extra_names=None):
    from .chart_identity import freeze_chart_identity
    freeze_chart_identity(fig)
    if locale=="en":
        fig.update_layout(title=msg(key,locale,**(values or {})))
        return fig
    axes={k:label(k,locale) for k in ("Date","Month","Period","Hour","Hour of day","Hours","hours","Observed hours","Solar time [h]","Daylight duration [h]","Mean duration per represented day [h]","Relative sunshine duration [%]","Total sky cover [tenths]","month_index","total_sky_cover_tenths","daylight_duration_h","relative_sunshine_pct")}
    axes.update({"hours":tr("explorer.hours",locale=locale),"Hour":tr("explorer.hour",locale=locale),"month_index":tr("explorer.month",locale=locale),"GHI [Wh/m²]":tr("solar.ghi_interval_axis",locale=locale),"global_horizontal_radiation_wh_m2":tr("solar.ghi_interval_axis",locale=locale),"date":tr("explorer.date",locale=locale),"month":tr("explorer.month",locale=locale),"series":tr("solar.explorer.series",locale=locale)})
    axes.update(extra_labels or {})
    names={str(t.name):label(str(t.name),locale) for t in fig.data if t.name}
    names.update(extra_names or {})
    for t in fig.data:
        old=getattr(t,"hovertemplate",None)
        if old:
            for a,b in sorted(axes.items(),key=lambda x:-len(x[0])):
                old=old.replace(a+"=",b+"=")
            if key=="sunshine_heatmap":old=old.replace("sunshine h/h",msg("sunshine_cell",locale))
            t.hovertemplate=old
        if t.type=="heatmap" and key=="sunshine_heatmap":
            vals=list(t.y);fig.update_yaxes(tickmode="array",tickvals=vals,ticktext=[calendar_label(str(v),locale) for v in vals])
    if fig.layout.coloraxis.colorbar.title.text=="month_index":fig.layout.coloraxis.colorbar.title.text=tr("explorer.month",locale=locale)
    if key in ("monthly","ratio_title","joint_title"):
        axis=fig.layout.xaxis
        if len(fig.data):
            vals=list(dict.fromkeys(x for t in fig.data for x in t.x))
            if vals and all(isinstance(v,(int,np.integer)) and 1<=v<=12 for v in vals):
                axis.update(tickmode="array",tickvals=vals,ticktext=[mon(v,locale) for v in vals])
    return mark_specific(fig,locale=locale,title_key="sky."+key,title_values=values,names=names,labels=axes)

def total_sunshine_display(fig,df,period,locale):
    from ..temporal_filtering import time_basis,CALENDAR_PROFILE
    from .solar_final import msg as solar_msg
    t=fig.data[0];y=np.asarray(t.y,dtype=float);x=list(t.x)
    low=int(np.nanargmin(y));high=int(np.nanargmax(y));q=quantity(SUN,locale)
    note=msg("total_note",locale,low=n(y[low],locale,2),high=n(y[high],locale,2),low_at=calendar_label(str(x[low]),locale),high_at=calendar_label(str(x[high]),locale),basis=solar_msg("basis_calendar" if time_basis(df)==CALENDAR_PROFILE else "basis_observed",locale))+" "+context(df,SUN,locale)
    return display(fig,locale,"total_title",values={"quantity":q,"period":label(period,locale)},extra_names={str(t.name):q}),note

def cumulative_sunshine_display(fig,locale):
    from .solar_final import label as solar_label
    q=quantity(SUN,locale);names={};rows=[]
    for t in fig.data:
        old=str(t.name);suffix=old.partition(" · ")[2];shown=q+(" · "+suffix if suffix else "")
        names[old]=shown;v=np.asarray(t.y,dtype=float);rows.append((float(v[np.isfinite(v)][-1]),shown))
        t.hovertext=[calendar_label(str(v),locale) for v in t.x]
        if t.hovertemplate:t.hovertemplate=t.hovertemplate.replace("%{x}","%{hovertext}")
    hover(fig,{k:solar_label(k,locale) for k in ("Accumulated","Monthly contribution","Calendar coverage")})
    low=min(rows,key=lambda r:r[0]);high=max(rows,key=lambda r:r[0])
    note=msg("cumulative_note",locale,low=n(low[0],locale,2),high=n(high[0],locale,2),low_name=low[1],high_name=high[1])
    vals=list(fig.data[0].x);fig.update_xaxes(tickmode="array",tickvals=vals,ticktext=[calendar_label(str(v),locale) for v in vals])
    return display(fig,locale,"cumulative_title",values={"quantity":q},extra_labels={"End of calendar month":solar_label("End of calendar month",locale),"Cumulative observed contribution [h]":msg("cumulative_axis",locale)},extra_names=names),note
