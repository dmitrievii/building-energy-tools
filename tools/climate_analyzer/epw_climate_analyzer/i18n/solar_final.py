"""E3E display adapters for residual solar families; no mutation of physical arrays."""
import logging
import re
import numpy as np
from .translator import tr
from .solar import label as solar_label
from .sunpath import label as path_label
from .explorer import calendar_label
from .temperature_specific import mark_specific
from .scientific import number,threshold,hours
from .wind import compass_label
from .solar_explorer import quantity
from .formatting import format_number

LABELS={
"Radiation component":"component","Diffuse":"diffuse","2D hemisphere":"hemisphere","3D dome":"dome",
"Show compass":"compass","Sky resolution":"resolution","Diffuse sky model":"model","Isotropic":"isotropic",
"Perez 1993 (research)":"perez","Thermal classification":"thermal","All conditions":"all",
"Quantity":"quantity","Period totals":"period_totals","Cumulative annual profile":"cumulative",
"Solar protection screening":"protection","End of calendar month":"end_month",
"Cumulative observed contribution [kWh/m²]":"cumulative_axis","Accumulated":"accumulated",
"Monthly contribution":"monthly_contribution","Calendar coverage":"coverage","Up":"up",
"Sky patch boundaries":"boundaries","Horizon compass":"horizon","Cardinal ticks":"cardinals",
"North arrow":"north_arrow","Compass labels":"compass_labels","Patch":"patch",
"kWh/m² per patch":"patch_unit"}
def msg(key,locale,**values):return tr("solar.final."+key,locale=locale,**values)
def label(value,locale):
    if value in LABELS:return msg(LABELS[value],locale)
    return path_label(value,locale)

def error(exc,locale):
    logging.getLogger(__name__).warning("Solar analysis: %s",exc)
    return str(exc) if locale=="en" else msg("unavailable",locale)

def display(fig,locale,key,*,values=None,names=None,labels=None):
    from .chart_identity import freeze_chart_identity
    freeze_chart_identity(fig)
    if locale=="en":
        fig.update_layout(title=msg(key,locale,**(values or {})))
        return fig
    return mark_specific(fig,locale=locale,title_key="solar.final."+key,title_values=values,names=names,labels=labels)

def hover(fig,translations):
    for t in fig.data:
        old=getattr(t,"hovertemplate",None)
        if old:
            for a,b in sorted(translations.items(),key=lambda x:-len(x[0])):
                old=re.sub(r"(^|<br>| · )"+re.escape(a)+r"(?=[ :=])",lambda m:m.group(1)+b,old)
            t.hovertemplate=old

def sky_display(fig,table,quantity_name,model,locale):
    from .chart_identity import freeze_chart_identity
    freeze_chart_identity(fig)
    component=label(quantity_name,locale)
    values=dict(component=component,model=label(model,locale),patches=str(len(table)))
    col={"Direct":"direct_kwh_m2","Diffuse":"diffuse_kwh_m2","Total":"total_kwh_m2"}[quantity_name]
    note=msg("sky_note",locale,**values,total=number(table[col].sum(),locale),valid=hours(table.attrs["valid_intervals"],locale))
    if model=="Perez 1993 (research)":note+=" "+msg("perez_warning",locale)
    names={}
    if locale!="en":
        for t in fig.data:
            if t.name:names[t.name]=label(t.name,locale)
            if t.name=="Compass labels":t.text=[compass_label(v,locale) for v in t.text]
            for obj in (t,getattr(t,"marker",None)):
                cb=getattr(obj,"colorbar",None)
                if cb is not None and cb.title.text:cb.title.text=label(cb.title.text,locale)
        if fig.layout.polar.angularaxis.ticktext:
            fig.layout.polar.angularaxis.ticktext=[compass_label(v,locale) for v in fig.layout.polar.angularaxis.ticktext]
        for axis in (fig.layout.scene.xaxis,fig.layout.scene.yaxis,fig.layout.scene.zaxis):
            if axis.title.text:axis.title.text=label(axis.title.text,locale)
        hover(fig,{"Patch":label("Patch",locale),"azimuth":path_label("Azimuth",locale),"Elevation":path_label("Elevation",locale)})
        for t in fig.data:
            if getattr(t,"hovertemplate",None):t.hovertemplate=t.hovertemplate.replace("kWh/m² per patch",msg("patch_unit",locale))
    return display(fig,locale,"sky_title",values=values,names=names),note

def plane(column,locale):
    from ..residual_findings import N
    return msg("plane_normal" if column==N else "plane_horizontal",locale)

def total_display(fig,df,column,period,locale):
    from ..temporal_filtering import time_basis,CALENDAR_PROFILE
    t=fig.data[0];y=np.asarray(t.y,dtype=float);x=list(t.x)
    q=quantity(column,locale)
    low=int(np.nanargmin(y));high=int(np.nanargmax(y))
    note=msg("total_note",locale,quantity=q,low=albedo_number(y[low],locale,2),high=albedo_number(y[high],locale,2),
             low_period=calendar_label(str(x[low]),locale),high_period=calendar_label(str(x[high]),locale),
             basis=msg("basis_calendar" if time_basis(df)==CALENDAR_PROFILE else "basis_observed",locale),plane=plane(column,locale))
    return display(fig,locale,"total_title",values={"quantity":q,"period":label(period,locale)},names={str(t.name):q},
                   labels={"Period":label("Period",locale)}),note

def cumulative_display(fig,column,locale):
    q=quantity(column,locale);names={};rows=[]
    for t in fig.data:
        old=str(t.name);suffix=old.partition(" · ")[2]
        shown=q+(" · "+suffix if suffix else "")
        names[old]=shown
        # The final cumulative value is already the canonical observed sum.
        values=np.asarray(t.y,dtype=float);finite=values[np.isfinite(values)]
        rows.append((float(finite[-1]),shown))
    low=min(rows,key=lambda a:a[0]);high=max(rows,key=lambda a:a[0])
    note=msg("cumulative_note",locale,low=albedo_number(low[0],locale,2),high=albedo_number(high[0],locale,2),
             low_name=low[1],high_name=high[1],plane=plane(column,locale))
    if locale!="en":
        hover(fig,{k:label(k,locale) for k in ("Accumulated","Monthly contribution","Calendar coverage")})
        for t in fig.data:
            t.hovertext=[calendar_label(str(v),locale) for v in t.x]
            if t.hovertemplate:t.hovertemplate=t.hovertemplate.replace("%{x}","%{hovertext}")
    if locale!="en" and len(fig.data):
        values=list(fig.data[0].x)
        fig.update_xaxes(tickmode="array",tickvals=values,ticktext=[calendar_label(str(v),locale) for v in values])
    return display(fig,locale,"cumulative_title",values={"quantity":q},names=names,labels={k:label(k,locale) for k in ("End of calendar month","Cumulative observed contribution [kWh/m²]")}),note

def protection_display(fig,df,v,locale,period,view):
    from .chart_identity import freeze_chart_identity
    freeze_chart_identity(fig)
    from ..aggregations import native_interval_hours
    from ..temporal_filtering import time_basis,CALENDAR_PROFILE
    from .nv import ext,extended_label
    dt=native_interval_hours(df);valid=float(v.notna().sum()*dt);eligible=float(v.sum())
    note=msg("protection_note",locale,eligible=hours(eligible,locale),valid=hours(valid,locale),share=number(100*eligible/valid,locale))
    if view=="map":
        note+=" "+ext("reference_map_note",locale)
        by_hour=v.groupby(df.index.hour).agg(["sum","count"])
        shares=(100*by_hour["sum"]/(by_hour["count"].replace(0,np.nan)*dt)).dropna()
        if not shares.empty:
            note+=" "+(ext("reference_peak",locale,time=f"{int(shares.idxmax()):02d}:00",share=number(shares.max(),locale)) if shares.max()>0 else msg("zero_hours",locale))
    else:
        y=np.asarray(fig.data[0].y,dtype=float);y=y[np.isfinite(y)]
        if len(y):note+=" "+ext("reference_range",locale,low=number(y.min(),locale),high=number(y.max(),locale))
        if time_basis(df)==CALENDAR_PROFILE:note+=" "+msg("basis_calendar",locale)
    from .shading_integration import msg as shading_msg
    note+=" "+shading_msg("screening_boundary",locale)
    screen=msg("protection",locale)
    title_values={"screen":screen,"period":extended_label(period.capitalize(),locale) if view=="total" else ext("reference_map",locale)+" · "+label(period.capitalize(),locale)}
    if locale=="en":fig.update_layout(title=tr("nv.ext.reference_title",locale=locale,**title_values))
    else:
        axes={k:label(k,locale) for k in ("Hours","Period","Day","Week","Month","Hour of day")}
        mark_specific(fig,locale=locale,title_key="nv.ext.reference_title",title_values=title_values,
                      names={"Solar protection screening":screen,"screen":screen},labels=axes)
        if view=="map":
            hover(fig,axes|{"screen":screen})
    return fig,note

def albedo_number(value,locale,decimals=3):
    return format_number(float(value),locale=locale,decimals=decimals,grouping=True)
