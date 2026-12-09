"""R2.47C: exact observation extrema for chronological presentation only.

No scientific aggregation, interpolation, source mutation or provider fetch.
Coarse view retains first/last/min/max finite observations per temporal bin.
Omitted missing runs never become false connecting lines. Detail returns
every original record in a sufficiently narrow viewport, including NaNs.
"""
from dataclasses import dataclass
import os
import numpy as np
import pandas as pd

MAX_BINS=1200
MIN_BINS=200
FIXED={"10min":10,"hourly":60,"daily":1440}

def enabled():
    return os.environ.get("IGE_R247C_CHRONOLOGICAL_LOD","0")=="1"

@dataclass(frozen=True)
class View:
    start:pd.Timestamp
    end:pd.Timestamp
    bins:int=800
    def __post_init__(self):
        if not MIN_BINS<=self.bins<=MAX_BINS or self.start>=self.end:
            raise ValueError("Invalid chronological display window")
    @property
    def exact_limit(self):
        return 4*self.bins

def supports(field):
    return (field.resolution in FIXED and field.statistic not in ("category","direction","paired_max_direction")
            and "direction" not in field.quantity and isinstance(field.values.index,pd.DatetimeIndex)
            and field.values.index.is_unique and not field.values.index.hasnans
            and field.values.index.is_monotonic_increasing and not field.values.index.nanosecond.any())

def clip(values,view):
    idx=values.index
    return values.iloc[idx.searchsorted(view.start,side="left"):idx.searchsorted(view.end,side="left")]

def coordinates(values,resolution,view):
    from .measured_memory import checkpoint
    v=clip(values,view)
    checkpoint("Chronological viewport detail",16*1024**2+len(v)*64)
    idx=pd.DatetimeIndex(v.index)
    stamps=idx.as_unit("ns").asi8
    y=pd.to_numeric(v,errors="coerce").to_numpy(dtype=float,na_value=np.nan)
    finite=np.isfinite(y)
    # NaN and missing label runs are distinct from valid continuity.
    gap=np.zeros(len(v),dtype=bool)
    gap[1:]=np.diff(stamps)>FIXED[resolution]*60*10**9
    breaks=gap.copy()
    breaks[1:] |= ~finite[:-1] | ~finite[1:]
    runs=np.cumsum(breaks,dtype=np.int64)
    if len(v)<=view.exact_limit:
        selected=np.arange(len(v),dtype=np.int64)
        mode="exact"
        bin_count=0
    else:
        span=int(view.end.value)-int(view.start.value)
        if span>np.iinfo(np.int64).max:raise ValueError("Viewport exceeds supported timestamp span")
        step=max(1,(span+view.bins-1)//view.bins)
        # Exact integer time buckets. No floating conversion of timestamps.
        ids=(stamps-view.start.value)//step
        positions=np.flatnonzero(finite)
        if len(positions):
            changes=np.flatnonzero(np.diff(ids[positions]))+1
            groups=np.split(positions,changes)
            picks=[]
            for g in groups:
                a=y[g]
                picks.extend((int(g[0]),int(g[-1]),int(g[np.argmin(a)]),int(g[np.argmax(a)])))
            selected=np.array(sorted(set(picks)),dtype=np.int64)
            bin_count=len(groups)
        else:
            selected=np.empty(0,dtype=np.int64)
            bin_count=0
        mode="extrema"
    x=[];out=[];previous=None
    for j in selected:
        j=int(j)
        # Only add a sentinel for an actual discontinuity between retained
        # records. Exact path preserves every source missing value itself.
        if previous is not None and (gap[j] if mode=="exact" else runs[j]!=runs[previous]):
            x.append(None);out.append(None)
        x.append(idx[j].isoformat())
        out.append(float(y[j]) if finite[j] else None)
        previous=j
    return x,out,{"mode":mode,"source_rows":len(v),"finite_rows":int(finite.sum()),
                  "retained_rows":len(selected),"vertices":len(x),"bins":view.bins,
                  "nonempty_bins":bin_count,"viewport":[view.start.isoformat(),view.end.isoformat()]}

def supports_overlay(specs,fields,display):
    from .universal_overlay import PREFIX
    return (enabled() and display=="Overlaid axes" and bool(specs)
            and all(s.resolution=="Native" and s.column.startswith(PREFIX)
                    and s.column[len(PREFIX):] in fields and supports(fields[s.column[len(PREFIX):]])
                    for s in specs)
            and any(len(fields[s.column[len(PREFIX):]].values)>4*800 for s in specs))

def full_view(specs,fields,bins=800):
    from .universal_overlay import PREFIX
    bounds=[]
    for spec in specs:
        v=fields[spec.column[len(PREFIX):]].values
        valid=np.flatnonzero(np.isfinite(pd.to_numeric(v,errors="coerce").to_numpy(dtype=float,na_value=np.nan)))
        if len(valid):bounds.append((v.index[valid[0]],v.index[valid[-1]]))
    if not bounds:raise ValueError("No valid selected observations")
    return View(min(a for a,b in bounds),max(b for a,b in bounds)+pd.Timedelta(nanoseconds=1),bins)

def viewport_controls(st,specs,fields,locale,source_id,*,full_override=None):
    """Explicit server viewport independent of scientific filter/export scope.

    Native Plotly relayout is local to the already delivered vertices; date
    controls request a new detail window. No unsupported JS event bridge.
    """
    import hashlib
    full=full_override if full_override is not None else full_view(specs,fields)
    key=hashlib.sha256(str((source_id,full.start,full.end,tuple(s.column for s in specs))).encode()).hexdigest()[:16]
    labels={
        "de":("Darstellungszeitraum","Gesamtzeitraum","Detailzeitraum","Von","Bis (einschließlich)","Darstellungsdichte","Übersicht: exakte Extremwerte je Zeitintervall. Detailzeitraum wählen, um Originalwerte abzurufen. Datenfilter und CSV bleiben unverändert."),
        "ru":("Период отображения","Весь период","Детальный период","С","По (включительно)","Плотность отображения","Обзор сохраняет точные экстремумы. Выберите детальный период для исходных значений. Фильтр данных и CSV не изменяются."),
        "en":("Display viewport","Full period","Detail period","From","Through (inclusive)","Display density","Overview preserves exact extrema in each time bin. Select a detail period to retrieve original values. Data filters and CSV remain unchanged."),
        "fr":("Période affichée","Période complète","Période détaillée","Du","Au (inclus)","Densité d’affichage","Vue d’ensemble : extrema exacts. Choisir une période détaillée pour les valeurs originales. Filtre et CSV inchangés."),
        "es":("Periodo visible","Periodo completo","Periodo detallado","Desde","Hasta (inclusive)","Densidad gráfica","Vista general: extremos exactos. Seleccione un periodo detallado para ver los valores originales. Filtro y CSV sin cambios."),
        "it":("Periodo visualizzato","Periodo completo","Periodo di dettaglio","Da","A (incluso)","Densità grafica","Panoramica con estremi esatti. Selezionare un periodo di dettaglio per i valori originali. Filtro e CSV invariati.")}
    title,all_label,detail_label,from_label,to_label,density,note=labels.get(locale,labels["en"])
    choice=st.radio(title,["full","detail"],format_func=lambda x:all_label if x=="full" else detail_label,
                    horizontal=True,key="_r247c_view_"+key)
    bins=st.selectbox(density,[400,800,1200],index=1,key="_r247c_bins_"+key)
    st.caption(note)
    if choice=="full":return View(full.start,full.end,bins)
    c1,c2=st.columns(2)
    lo=c1.date_input(from_label,value=full.start.date(),min_value=full.start.date(),max_value=(full.end-pd.Timedelta(nanoseconds=1)).date(),key="_r247c_from_"+key)
    hi=c2.date_input(to_label,value=min(full.start.date()+pd.Timedelta(days=6), (full.end-pd.Timedelta(nanoseconds=1)).date()),min_value=full.start.date(),max_value=(full.end-pd.Timedelta(nanoseconds=1)).date(),key="_r247c_to_"+key)
    if hi<lo:raise ValueError("Reversed display viewport")
    zone=full.start.tz
    start=max(full.start,pd.Timestamp(lo,tz=zone))
    end=min(full.end,pd.Timestamp(hi,tz=zone)+pd.DateOffset(days=1))
    return View(start,end,bins)

def export_note(locale):
    notes={
        "en":"Filtered data CSV contains every filtered native record. Chart data CSV contains only displayed points.",
        "de":"Gefilterte CSV enthält alle gefilterten Originalwerte. Diagramm-CSV enthält nur dargestellte Punkte.",
        "ru":"CSV отфильтрованных данных содержит все исходные записи в фильтре. CSV графика содержит только отображаемые точки.",
        "fr":"Le CSV filtré contient toutes les valeurs originales filtrées. Le CSV du graphique contient les points affichés.",
        "es":"El CSV filtrado incluye todos los registros nativos filtrados. El CSV del gráfico incluye solo los puntos mostrados.",
        "it":"Il CSV filtrato contiene tutti i dati nativi filtrati. Il CSV del grafico contiene solo i punti visualizzati."}
    return notes.get(locale,notes["en"])
