"""E8C temporal shading presentation. Canonical arrays and CSV remain unchanged."""
from .translator import tr
from .shading_geometry import n,mark
from .explorer import option_label,calendar_label,localize_calendar_ticks
from ..aggregations import native_interval_hours
import pandas as pd

def msg(key,locale="en",**values):
    return tr("shading.temporal."+key,locale=locale,**values)

LABELS={"Mean shaded aperture":"area","Shading occurrence":"occurrence","Intercepted direct irradiation":"energy","Direct-beam reduction":"reduction","Shading device":"device","All devices":"all","Monthly hourly profiles":"profiles","Minimum shaded window area [%]":"threshold","Months":"months","Energy-weighted reduction":"weighted","Missing or undefined":"missing","Valid duration":"valid_duration"}
EXISTING={"Quantity":"solar.final.quantity","Chart type":"explorer.chart_type","Heat map":"explorer.heatmap","Monthly rose":"solar.monthly_rose","Analysis year":"utci.year","Heat-map aggregation":"explorer.heatmap_aggregation","Compare across":"explorer.compare_across","Statistic":"explorer.statistic","Day":"explorer.day","Week":"explorer.week","Month":"explorer.month","Year":"explorer.year","Hour of day":"explorer.hour","Daily":"period.daily","Weekly":"period.weekly","Monthly":"period.monthly","Mean":"stat.mean","Maximum":"stat.maximum","Minimum":"stat.minimum","Total":"explorer.total","Overhang":"shading.geometry.overhang","Left fin":"shading.geometry.left","Right fin":"shading.geometry.right"}

def shown(value,locale):
    if value in LABELS:return msg(LABELS[value],locale)
    if value in EXISTING:return tr(EXISTING[value],locale=locale)
    return option_label(value,locale)

def month(m,locale,short=False):
    return tr(f"calendar.month_{int(m)}_"+("short" if short else "long"),locale=locale)

def display(fig,metric,locale,*,style,device="All devices",period=None):
    from .chart_identity import freeze_chart_identity
    freeze_chart_identity(fig)
    if locale!="en":
        q=shown(metric,locale);d=shown(device,locale)
        title_key={"calendar":"calendar_title","profiles":"profiles_title","rose":"rose_title","cells":"cells_title"}[style]
        values={"metric":q}
        if style in ("calendar","cells"):values["device"]=d
        if style=="calendar":values["period"]=shown({"day":"Daily","week":"Weekly","month":"Monthly"}[period],locale)
        fig.layout.title.text=msg(title_key,locale,**values)
        if style=="rose":
            fig.layout.polar.angularaxis.ticktext=[month(m,locale,True) for m in range(1,13)]
            for trace in fig.data:
                trace.name=shown(trace.name,locale)
                trace.text=[month(m,locale,True) for m in range(1,13)]
                trace.hovertemplate=trace.hovertemplate.replace("%{customdata[0]}","%{text}").replace("All devices",msg("all",locale)).replace("Valid duration",msg("valid_duration",locale))
        else:
            localize_calendar_ticks(fig,locale)
            for axis in (fig.layout.xaxis,fig.layout.yaxis):
                if axis.title.text:axis.title.text=shown(axis.title.text,locale)
            if style=="profiles":
                fig.layout.yaxis.title.text=q+" [%]"
                for trace in fig.data:trace.name=calendar_label(trace.name,locale)
            for trace in fig.data:
                hover=trace.hovertemplate
                if hover:
                    for raw in ("Missing or undefined","Valid duration",device,metric,"Hour of day","Day","Week","Month","Year"):
                        if raw: hover=hover.replace(raw,shown(raw,locale))
                    trace.hovertemplate=hover
    return mark(fig,locale)

def f(value,locale,dec=1):
    return n(value,locale,dec,True)

def temporal_note(frame,metric,device,threshold,locale):
    from ..shading_findings import _valid
    from ..shading_calendar import VALUE,EVENT,ENERGY_COLUMN,DENOM
    from ..shading_temporal import AREA,ENERGY,REDUCTION
    if frame is None or frame.empty:return msg("no_intervals",locale)
    dt=native_interval_hours(frame);d=shown(device,locale)
    num=lambda v,dec=1:f(v,locale,dec)
    if metric==AREA:
        v=_valid(frame,VALUE).dropna()
        if v.empty:return msg("no_front",locale)
        note=msg("area_note",locale,device=d,count=num(len(v),0),hours=num(len(v)*dt),mean=num(v.mean()),max=num(v.max()))
    elif metric=="Shading occurrence":
        v=_valid(frame,EVENT).dropna()
        if v.empty:return msg("no_front",locale)
        hits=int(v.ge(100.).sum())
        note=msg("occurrence_note",locale,device=d,threshold=n(threshold,locale,0 if float(threshold).is_integer() else 1),hits=num(hits*dt),eligible=num(len(v)*dt),share=num(100*hits/len(v)),count=num(len(v),0))
    elif metric==ENERGY:
        v=_valid(frame,ENERGY_COLUMN).dropna()
        if v.empty:return msg("no_energy",locale)
        note=msg("energy_note",locale,device=d,energy=num(v.sum()),count=num(len(v),0),hours=num(len(v)*dt))
    elif metric==REDUCTION:
        energy=_valid(frame,ENERGY_COLUMN);denom=_valid(frame,DENOM)
        paired=energy.notna()&denom.gt(0)
        if not paired.any():return msg("no_direct",locale)
        blocked=energy[paired].sum();incident=denom[paired].sum()
        note=msg("reduction_note",locale,device=d,blocked=num(blocked),incident=num(incident),share=num(100*blocked/incident))
    else:raise ValueError("Unknown shading metric")
    return note+" "+msg("scope",locale)

def monthly_note(monthly,metric,year,locale):
    from ..shading_temporal import TOTAL_DEVICE,ENERGY,REDUCTION,UNITS
    s=pd.to_numeric(monthly[TOTAL_DEVICE],errors="coerce").dropna()
    if s.empty:return msg("no_monthly",locale)
    parts=[msg("monthly_note",locale,metric=shown(metric,locale),year=str(year) if year is not None else msg("unspecified",locale),max=f(s.max(),locale),min=f(s.min(),locale),unit=UNITS[metric],month=month(int(s.idxmax()),locale))]
    parts.append(msg("sum",locale,value=f(s.sum(),locale)) if metric==ENERGY else msg("ratio" if metric==REDUCTION else "mean",locale))
    parts.extend([msg("disjoint",locale),msg("scope",locale)])
    return " ".join(parts)

def cells_note(cells,metric,device,year,locale):
    from ..shading_temporal import UNITS
    if cells is None or cells.empty or device not in cells:return msg("no_intervals",locale)
    v=pd.to_numeric(cells[device],errors="coerce").dropna()
    if v.empty:return msg("no_intervals",locale)
    m,h=map(int,v.idxmax())
    return msg("cells_note",locale,device=shown(device,locale),metric=shown(metric,locale),month=month(m,locale),year=str(year) if year is not None else msg("unspecified",locale),hour=f"{h:02d}",max=f(v.max(),locale),mean=f(v.mean(),locale),unit=UNITS[metric])+" "+msg("scope",locale)
