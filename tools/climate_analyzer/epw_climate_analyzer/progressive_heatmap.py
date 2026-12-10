"""R2.47E: presentation-only progressive regular-calendar heat maps.

Never replace the authoritative daily matrix. Monthly overview means are
explicit display summaries, not a substitute for native scientific data.
Contours operate on a bounded exact daily window with original cell centers.
"""
from dataclasses import dataclass
import hashlib
import os
import numpy as np
import pandas as pd
import plotly.graph_objects as go
from . import longterm_heatmap_transport as lt,heatmap_presentation as hp

MAX_DETAIL_DAYS=1830
MAX_OVERVIEW_MONTHS=2400

def enabled():
    return os.environ.get("IGE_R247E_PROGRESSIVE_HEATMAP","1")=="1"

def candidate(fig):
    if not enabled():return None
    t=lt._candidate(fig)
    if t is None or lt._regular_dates(t) is None:return None
    if t.customdata is not None or t.text is not None or t.texttemplate or t.zsmooth not in (None,False):return None
    # px.imshow uses a shared coloraxis even for one heatmap. Only an
    # explicit finite global color domain is admitted, and it stays fixed.
    scale=getattr(fig.layout,t.coloraxis) if t.coloraxis else t
    lo,hi=(scale.cmin,scale.cmax) if t.coloraxis else (t.zmin,t.zmax)
    if lo is None or hi is None or not np.isfinite([lo,hi]).all() or hi<=lo:return None
    if fig.layout.shapes or fig.layout.images or fig.layout.annotations:return None
    if len(fig.data)!=1:return None
    # Keep unsupported irregular, categorical, circular and mixed grids unchanged.
    if hp._eligible(fig,t) is None:return None
    if len(pd.period_range(t.x[0],t.x[-1],freq="M"))>MAX_OVERVIEW_MONTHS:return None
    return t

@dataclass(frozen=True)
class View:
    mode:str
    first:str
    last:str
    def __post_init__(self):
        if self.mode not in ("monthly","daily","full") or self.first>self.last:raise ValueError("Invalid calendar viewport")
        if self.mode=="daily" and (pd.Timestamp(self.last)-pd.Timestamp(self.first)).days+1>MAX_DETAIL_DAYS:
            raise ValueError("Daily detail exceeds five-year display budget")

def controls(st,fig,t,local,key):
    from .i18n import get_locale
    locale=get_locale(st.session_state)
    labels={
        "en":("Calendar display","Monthly overview","Daily detail","Full daily tiles","Detail start year","Detail years","Monthly overview: mean of available daily cells for each clock hour; hover shows the valid cell count. Daily detail retains every original cell. Contours require daily detail. Report and chart CSV retain the full exact daily matrix."),
        "de":("Kalenderdarstellung","Monatsübersicht","Tagesdetail","Alle Tageskacheln","Startjahr","Detailjahre","Monatsübersicht: Mittel der verfügbaren Tageszellen je Stunde; Anzahl im Hover. Tagesdetail zeigt Originalzellen. Konturen nur im Tagesdetail. Bericht und Diagramm-CSV behalten die vollständige Tagesmatrix."),
        "es":("Vista de calendario","Vista mensual","Detalle diario","Todos los días","Año inicial","Años de detalle","Media mensual de celdas diarias disponibles por hora; cantidad al pasar el cursor. Contornos solo en detalle diario. Informe y CSV conservan la matriz diaria completa."),
        "ru":("Масштаб календаря","Месячный обзор","Дневная детализация","Все дневные ячейки","Начальный год","Лет детализации","Месячный обзор: среднее доступных дневных ячеек каждого часа, число ячеек при наведении. Изолинии только в дневном режиме. Отчёт и CSV сохраняют полную исходную матрицу.")}
    a,b,c,d,e,f,note=labels.get(locale,labels["en"])
    first,last=str(t.x[0]),str(t.x[-1])
    years=list(range(int(first[:4]),int(last[:4])+1))
    prefix="_r247e_"+hashlib.sha256(str((key,first,last,len(t.y))).encode()).hexdigest()[:20]
    store=dict(st.session_state.get("_r247e_view_preferences",{}))
    prefs=dict(store.get(prefix,{}))
    def save():
        store.pop(prefix,None);store[prefix]=dict(prefs)
        while len(store)>64:store.pop(next(iter(store)))
        st.session_state["_r247e_view_preferences"]=store
    contour=local["mode"]!=hp.TILES
    # The mode has its own widget identity; contours cannot trigger an
    # unbounded full-period contour render even when the previous view was full.
    if contour:
        mode="daily"
        st.caption(c+" · "+local["mode"])
    else:
        modes=["monthly","daily","full"]
        mode=st.radio(a,modes,index=modes.index(prefs.get("mode","monthly")),format_func=lambda x:{"monthly":b,"daily":c,"full":d}[x],
                      horizontal=True,key=prefix+"_mode")
        prefs["mode"]=mode
    st.caption(note)
    if mode!="daily":
        save()
        return View(mode,first,last)
    c1,c2=st.columns(2)
    year=c1.selectbox(e,years,index=years.index(prefs.get("year",years[0])),key=prefix+"_year")
    span=c2.selectbox(f,[1,3,5],index=[1,3,5].index(prefs.get("span",1)),key=prefix+"_span")
    prefs.update(year=year,span=span);save()
    lo=max(first,f"{year:04d}-01-01")
    hi=min(last,f"{year+span-1:04d}-12-31")
    return View("daily",lo,hi)

def matrix_digest(z):
    data=np.array(z,dtype="<f8",order="C",copy=True)
    data.view("<u8")[np.isnan(data)]=0x7ff8000000000000
    return hashlib.sha256(data.tobytes(order="C")).hexdigest()

def select(t,view):
    """Return exact date edges for summary, centers for exact detail."""
    from .measured_memory import checkpoint
    z=np.asarray(t.z,dtype=float)
    dates=pd.DatetimeIndex(pd.to_datetime(t.x,format="%Y-%m-%d"))
    if view.mode=="full":return dict(x=t.x,z=z,counts=None,labels=None,first=str(t.x[0]),last=str(t.x[-1]))
    a=dates.searchsorted(pd.Timestamp(view.first),side="left")
    b=dates.searchsorted(pd.Timestamp(view.last),side="right")
    if a>=b:raise ValueError("Empty calendar viewport")
    dates=dates[a:b];source=z[:,a:b]
    checkpoint("Progressive heatmap display",16*1024**2+source.size*24)
    if view.mode=="daily":
        return dict(x=tuple(t.x[a:b]),z=source,counts=None,labels=None,first=str(t.x[a]),last=str(t.x[b-1]))
    # Real calendar month geometry: edges correspond to the represented
    # original daily cell edges, including leap years and partial endpoints.
    periods=dates.to_period("M")
    changes=np.flatnonzero(periods.asi8[1:]!=periods.asi8[:-1])+1
    starts=np.r_[0,changes];stops=np.r_[changes,len(dates)]
    out=np.full((z.shape[0],len(starts)),np.nan,dtype=float)
    counts=np.zeros(out.shape,dtype=np.int32)
    for i,(l,r) in enumerate(zip(starts,stops)):
        values=source[:,l:r];valid=np.isfinite(values)
        n=valid.sum(axis=1);counts[:,i]=n
        out[:,i]=np.divide(np.where(valid,values,0.).sum(axis=1),n,
                           out=np.full(z.shape[0],np.nan),where=n>0)
    half=pd.Timedelta(hours=12)
    edges=[(dates[l]-half).isoformat() for l in starts]+[(dates[-1]+half).isoformat()]
    labels=[str(periods[l]) for l in starts]
    return dict(x=edges,z=out,counts=counts,labels=labels,first=str(dates[0].date()),last=str(dates[-1].date()))

def display_figure(fig,view,local,*,locale="en"):
    """Small clone made from canonical trace properties, not a full figure clone.

    The canonical tile figure remains intact for CSV and report capture. Its
    global color domain is retained; summary does not redefine its scale.
    """
    from .measured_memory import checkpoint,chart_checkpoint
    t=next(t for t in fig.data if t.type=="heatmap" and not hp._meta(t).get("presentation_only_trace"))
    if view.mode=="full":
        return fig
    item=select(t,view)
    # Copy the trace metadata/style without copying the complete matrix.
    # to_plotly_json() deep-copies arrays, so enumerate non-data properties.
    attrs={k:getattr(t,k) for k in t._props if k not in ("type","x","z","customdata","text","hovertemplate","x0","dx","xtype","uid")}
    z=item["z"]
    attrs.update(x=item["x"],z=z,meta={**hp._meta(t),"r247e_view":view.mode},hoverongaps=False)
    if item["counts"] is not None:
        labels=np.broadcast_to(np.array(item["labels"],dtype=object),z.shape)
        cd=np.empty((*z.shape,2),dtype=object)
        cd[:,:,0]=labels;cd[:,:,1]=item["counts"]
        mean,count={"de":("Mittelwert","Gültige Tageszellen"),"es":("Media","Celdas diarias válidas"),"ru":("Среднее","Валидные дневные ячейки")}.get(locale,("Mean","Valid daily cells"))
        attrs.update(customdata=cd,hovertemplate="%{customdata[0]} · %{y}:00<br>"+mean+": %{z}<br>"+count+": %{customdata[1]}<extra></extra>")
    else:
        attrs["hovertemplate"]=t.hovertemplate
    # Canonical legend carrier is tiny and represents the full data domain.
    from .dynamic_heatmap_legend import LAYER
    carriers=[x for x in fig.data if hp._meta(x).get(LAYER)]
    clone=go.Figure(data=[go.Heatmap(**attrs),*carriers],layout=fig.layout)
    if t.coloraxis:
        owner=getattr(clone.layout,t.coloraxis)
        owner.cauto=False
        lo,hi=owner.cmin,owner.cmax
    else:
        clone.data[0].zauto=False
        lo,hi=t.zmin,t.zmax
    # Legend carrier is invisible, but move its anchor into the viewport
    # rather than leaving a coordinate outside the selected period.
    for carrier in clone.data[1:]:
        carrier.x=[item["first"]]*2
    mode_label={"de":("Monatsmittel der Tageszellen","Tagesdetail"),"es":("Media mensual de celdas diarias","Detalle diario"),"ru":("Месячное среднее дневных ячеек","Дневная детализация")}.get(locale,("Monthly mean of daily cells","Daily detail"))
    clone.update_layout(title_text=str(fig.layout.title.text or "")+" · "+mode_label[0 if view.mode=="monthly" else 1]+" · "+item["first"]+" — "+item["last"])
    meta=dict(clone.layout.meta or {})
    contract={"mode":view.mode,"first":item["first"],"last":item["last"],
              "source_shape":list(np.shape(t.z)),"shape":list(z.shape),
              "matrix_sha256":matrix_digest(z),"contour":False,
              "aggregation":"available_daily_cell_mean" if view.mode=="monthly" else "exact_daily_cells",
              "global_zmin":lo,"global_zmax":hi}
    clone.update_layout(meta={**meta,"r247e_progressive":contract})
    # Explicit bounds preserve actual first/last cell edges.
    lo=pd.Timestamp(item["first"])-pd.Timedelta(hours=12);hi=pd.Timestamp(item["last"])+pd.Timedelta(hours=12)
    clone.update_xaxes(type="date",range=[lo.isoformat(),hi.isoformat()],autorange=False,
                      tickmode="auto",tickvals=None,ticktext=None,tickformat="%b %Y" if view.mode=="monthly" else "%d %b %Y")
    if view.mode=="daily" and local["mode"]!=hp.TILES:
        # Keep original contour semantics: no smoothing/gap filling. Global
        # default level spacing, but bounded exact daily grid for geometry.
        # Full source color-scale carrier may hide its legend after presentation.
        original_scale=t.showscale
        try:
            t.showscale=True
            original=hp._eligible(fig,t)
        finally:t.showscale=original_scale
        spacing=local["interval"]
        if not spacing and original is not None:
            levels=hp._levels(original[3],original[4],original[2],0)
            if levels is not None:spacing=levels["size"]
        # The canonical carrier owns the scale; allow eligibility on clone
        # and restore its hidden source legend before the contour operation.
        heat=clone.data[0]
        old_scale=heat.showscale
        heat.showscale=True
        hp._apply_heatmap_geometry(clone,local["mode"],interval=spacing,labels=local["labels"],
                                  width=local["width"],contrast=local["contrast"])
        heat.showscale=old_scale
        for trace in clone.data:
            if trace.type=="contour":
                trace.showscale=False if carriers or trace.coloraxis else local["mode"]==hp.CONTOURS
        contract["contour"]=any(x.type=="contour" for x in clone.data)
        clone.layout.meta={**dict(clone.layout.meta or {}),"r247e_progressive":contract}
    chart_checkpoint(clone)
    return clone
