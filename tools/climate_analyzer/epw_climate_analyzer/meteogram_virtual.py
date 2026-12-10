"""R2.47D: bounded publication of independent native-reference panels.

The page is presentation state only. It never limits scientific filters,
configured series, exact exports, or provider data. No hidden panel figures.
"""
from dataclasses import dataclass,replace
import hashlib
import os
import numpy as np
import pandas as pd
import plotly.graph_objects as go
from . import chronological_lod as lod,universal_overlay as u,timeseries as ts

MAX_PANELS=2
EXACT_PANEL_LIMIT=4800

def enabled():
    return os.environ.get("IGE_R247D_METEOGRAM","1")=="1"

def native_specs(specs,fields):
    # All selected records must have native reference authority. The old
    # interval/aggregate export semantics remain on the existing route.
    valid=bool(specs) and all(s.resolution=="Native" and s.column.startswith(u.PREFIX)
        and s.column[len(u.PREFIX):] in fields and s.unit==fields[s.column[len(u.PREFIX):]].unit
        and isinstance(fields[s.column[len(u.PREFIX):]].values.index,pd.DatetimeIndex)
        and fields[s.column[len(u.PREFIX):]].values.index.is_unique
        and fields[s.column[len(u.PREFIX):]].values.index.is_monotonic_increasing
        and not fields[s.column[len(u.PREFIX):]].values.index.hasnans
        for s in specs)
    return valid and len({str(fields[s.column[len(u.PREFIX):]].values.index.tz) for s in specs})==1

def supports(specs,fields,display):
    return enabled() and display=="Multi-panel meteogram" and native_specs(specs,fields)

@dataclass(frozen=True)
class Page:
    number:int
    size:int
    total:int
    def __post_init__(self):
        if not 1<=self.size<=MAX_PANELS or self.total<1 or not 1<=self.number<=self.count:
            raise ValueError("Invalid meteogram panel page")
    @property
    def count(self):return (self.total+self.size-1)//self.size
    @property
    def indices(self):
        start=(self.number-1)*self.size
        return range(start,min(self.total,start+self.size))

def common_view(specs,fields):
    from .measured_memory import checkpoint
    bounds=[]
    for spec in specs:
        f=fields[spec.column[len(u.PREFIX):]]
        checkpoint("Meteogram observed envelope",16*1024**2+len(f.values)*32)
        v=u._values(f)
        valid=np.flatnonzero(v.notna().to_numpy())
        if len(valid):bounds.append((v.index[valid[0]],v.index[valid[-1]]))
    if not bounds:raise ValueError("No valid selected observations")
    return lod.View(min(a for a,b in bounds),max(b for a,b in bounds)+pd.Timedelta(nanoseconds=1))

def controls(st,specs,fields,locale,source_id):
    labels={
        "en":("Panels per page","Panel page","Visible panels {first}–{last} of {total}. Only these panels are rendered; the exact export contains all configured series.","Select a narrower detail period to display every original observation of this series. No categorical or circular values are reduced."),
        "de":("Diagramme pro Seite","Diagrammseite","Sichtbare Diagramme {first}–{last} von {total}. Der exakte Export enthält alle konfigurierten Reihen.","Wählen Sie einen kürzeren Detailzeitraum. Kategorien und Richtungen werden nicht reduziert."),
        "es":("Paneles por página","Página de paneles","Paneles visibles {first}–{last} de {total}. La exportación exacta incluye todas las series configuradas.","Seleccione un período de detalle más corto. No se reducen las categorías ni las direcciones."),
        "ru":("Панелей на страницу","Страница панелей","Панели {first}–{last} из {total}. Точный экспорт включает все настроенные ряды.","Выберите более короткий период. Категории и направления не прореживаются.")}
    t=labels.get(locale,labels["en"])
    full=common_view(specs,fields)
    view=lod.viewport_controls(st,specs,fields,locale,source_id,full_override=full)
    key=hashlib.sha256(str((source_id,tuple((s.column,s.label,s.resolution) for s in specs),full.start,full.end)).encode()).hexdigest()[:16]
    size=st.selectbox(t[0],[1,2],index=1,key="_r247d_size_"+key)
    count=(len(specs)+size-1)//size
    number=st.selectbox(t[1],list(range(1,count+1)),key=f"_r247d_page_{key}_{size}")
    page=Page(number,size,len(specs))
    st.caption(t[2].format(first=page.indices.start+1,last=page.indices.stop,total=len(specs)))
    return page,view,t[3]

def panel(spec,field,view,ordinal,*,detail_note="Select a narrower detail period."):
    from .measured_memory import checkpoint,chart_checkpoint
    if spec.resolution!="Native" or spec.unit!=field.unit:raise ValueError("Native series mismatch")
    v=lod.clip(field.values,view)
    checkpoint("Meteogram independent panel",16*1024**2+len(v)*64 if lod.supports(field) else 32*1024**2)
    fig=go.Figure()
    status="PASS"
    if lod.supports(field):
        x,y,receipt=lod.coordinates(field.values,field.resolution,view)
        dash,width,opacity=ts._validate_style(spec)
        color=spec.color or u.metric_color(field.quantity)
        fig.add_trace(go.Scatter(x=x,y=y,mode="lines+markers" if receipt["mode"]=="extrema" or len(v)<=300 else "lines",
            name=spec.label+" · Native",line={"color":color,"dash":dash,"width":width},
            marker={"color":color,"size":3},opacity=opacity,connectgaps=False,
            meta={"ige_time_kind":"reference_label","source_code":field.code,"variable":field.quantity,
                  "unit":field.unit,"resolution":field.resolution,"aggregation":field.statistic,"r247c_lod":receipt},
            hovertemplate="%{x}<br>%{y} "+field.unit+"<extra>%{fullData.name}</extra>"))
    elif len(v)<=min(EXACT_PANEL_LIMIT,view.exact_limit):
        # Categorical, circular and variable-cadence labels stay exact;
        # use the existing gap and marker semantics, never scalar extrema.
        cropped=replace(field,values=v,bounds=None)
        table=u._native_table(cropped,spec,view.start,view.end)
        trace=u._native_trace(cropped,spec,table)
        receipt={"mode":"exact","source_rows":len(v),"retained_rows":len(v),"vertices":len(trace.x)}
        trace.meta={**trace.meta,"r247c_lod":receipt}
        fig.add_trace(trace)
    else:
        status="DETAIL_REQUIRED"
        receipt={"mode":"detail_required","source_rows":len(v),"retained_rows":0,"vertices":0}
        fig.add_annotation(text=detail_note,x=.5,y=.5,xref="paper",yref="paper",showarrow=False)
    end=view.end if view.end-view.start>=pd.Timedelta(minutes=1) else view.start+pd.Timedelta(minutes=1)
    fig.update_layout(title="Climate meteogram",height=340,template="plotly_white",hovermode="closest",
        xaxis={"title":"Time","type":"date","range":[view.start,end]},
        yaxis={"title":spec.unit,"type":"category" if field.statistic=="category" else "linear"},
        meta={"ige_overlay_contract":"R243C-reference-overlay-v1","display":"Multi-panel meteogram",
              "r247d_panel":{"ordinal":ordinal,"source_code":field.code,"status":status,**receipt}},
        margin={"t":55,"b":45},legend={"orientation":"h"})
    chart_checkpoint(fig)
    return fig

def iter_panels(specs,fields,view,page,*,detail_note="Select a narrower detail period."):
    if not native_specs(specs,fields) or page.total!=len(specs):raise ValueError("Invalid native meteogram configuration")
    for i in page.indices:
        spec=specs[i]
        yield i,panel(spec,fields[spec.column[len(u.PREFIX):]],view,i+1,detail_note=detail_note)
