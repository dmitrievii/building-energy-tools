"""Provider-independent measured analytical admission (R2.42F).

Physical mappings are never guessed here. Native-only Swiss fields retain
their qualified source identity, units, statistics and calendar. Routing
families are presentation only. All multi-depth values are original records.
"""
from dataclasses import dataclass
import re
import numpy as np
import pandas as pd

# Exact registered code families, used only for the existing navigation.
_SWISS_FAMILIES=(
    ("Temperature",("tre","tso","tnd","th","xcd","xchill","xno","xhs")),
    ("Humidity and Psychrometrics",("presta","pp","ph","pv","ure","tde")),
    ("Solar and Radiation",("olo","osr","gh","gre","oli","ods")),
    ("Sky and Daylight",("sre","sh")),
    ("Wind and Ventilation",("fkl","fu","fve","fh","dkl","wcc")),
    ("Precipitation and Snow",("rr","rh","hn","hto","ere")),
)
# No unknown code is admitted by prefix alone. This is called after exact
# native dictionary and inventory reconciliation in the existing normalizer.
def swiss_page(code):
    for page,prefixes in _SWISS_FAMILIES:
        if code.startswith(prefixes):return page
    raise ValueError("No classified native Swiss analytical domain")

def swiss_native_field(network,code,norm,audit):
    from . import measured_science as science
    from .meteoswiss_native_statistics import native_spec,native_metadata_matches
    spec=native_spec(network,code)
    if spec is None or audit.get("status")!="native_matched" or not norm.attrs.get("native_only"):
        raise ValueError("Unqualified native Swiss source")
    if not native_metadata_matches(spec,audit.get("resolution"),audit.get("unit"),audit.get("description")):
        raise ValueError("Native Swiss metadata mismatch")
    if norm.attrs.get("quantity")!=spec.quantity or norm.attrs.get("statistic")!=spec.statistic:
        raise ValueError("Native Swiss normalization identity mismatch")
    unit=spec.output_unit or spec.unit
    if norm.attrs.get("unit")!=unit or norm.attrs.get("resolution")!=spec.resolution:
        raise ValueError("Native Swiss output unit/resolution mismatch")
    stat="category" if spec.statistic=="categorical" else spec.statistic
    values=norm.value.astype("string") if stat=="category" else pd.to_numeric(norm.value,errors="coerce").astype(float)
    if stat!="category":values=values.where(np.isfinite(values))
    return science.Field(code,spec.quantity,unit,stat,science.RES[spec.resolution],
        "MeteoSwiss "+network+" / "+spec.calendar+"; published source statistic; physical bounds not established",
        values,evidence=spec.description,domain=swiss_page(code),native_title=spec.description,
        native_only=True,calendar=spec.calendar)

def field_group(field):
    from . import measured_science as science
    return field.domain or science.GROUPS.get(field.quantity)

_DEPTH=re.compile(r"ground_temperature_(\d+)_(\d+)m_c")
def ground_depth(quantity):
    m=_DEPTH.fullmatch(str(quantity))
    return float(m[1]+"."+m[2]) if m else None

@dataclass(frozen=True)
class DepthField:
    code:str
    depth_m:float
    field:object

def depth_groups(fields):
    """Same native resolution/statistic/unit only; do not merge source aliases."""
    groups={}
    for field in fields.values():
        d=ground_depth(field.quantity)
        if d is None or field.unit!="°C" or field.native_only or not field.values.notna().any():continue
        if field.statistic in ("category","direction","paired_max_direction"):continue
        key=(field.resolution,field.statistic,field.unit,field.calendar)
        groups.setdefault(key,[]).append(DepthField(field.code,d,field))
    return {k:tuple(sorted(v,key=lambda x:(x.depth_m,x.code))) for k,v in groups.items()
            if len({x.depth_m for x in v})>=2}

def depth_frame(sensors,labels):
    """Align existing reference labels, never fill/interpolate missing values."""
    idx=pd.DatetimeIndex(labels)
    if idx.tz is None or idx.has_duplicates:raise ValueError("Unique aware filter labels required")
    if len({x.code for x in sensors})!=len(sensors):raise ValueError("Duplicate sensor identity")
    out={}
    for s in sensors:
        v=pd.to_numeric(s.field.values,errors="coerce").astype(float).reindex(idx)
        out[s.code]=v.where(np.isfinite(v)&(v>=-273.15))
    return pd.DataFrame(out,index=idx).sort_index()

def depth_points(sensors,frame,label):
    if label not in frame.index:raise ValueError("Unknown reference label")
    return pd.DataFrame([{"code":s.code,"depth_m":s.depth_m,"temperature_c":float(frame.at[label,s.code]),
                           "source_reference":s.field.reference} for s in sensors
                         if pd.notna(frame.at[label,s.code])],
                         columns=["code","depth_m","temperature_c","source_reference"])

TEXT={
 "en":("Measured ground temperatures — multiple depths","Native resolution / statistic","Reference label",
       "Aligned published labels only; no common physical observation window, interpolation or calculated temperatures.",
       "Temperature [°C]","Depth below ground [m]","Download aligned native measurements","No observed values on this reference label","Record position"),
 "de":("Gemessene Bodentemperaturen — mehrere Tiefen","Native Auflösung / Statistik","Bezugszeitpunkt",
       "Nur veröffentlichte Bezugszeitpunkte; keine gemeinsamen Messintervalle, Interpolation oder berechneten Temperaturen.",
       "Temperatur [°C]","Tiefe unter Gelände [m]","Ausgerichtete Originalmesswerte herunterladen","Keine Messwerte zu diesem Bezugszeitpunkt","Position"),
 "es":("Temperaturas medidas del suelo — varias profundidades","Resolución / estadística nativa","Etiqueta temporal",
       "Solo etiquetas publicadas; sin intervalos físicos comunes, interpolación ni temperaturas calculadas.",
       "Temperatura [°C]","Profundidad bajo el suelo [m]","Descargar mediciones nativas alineadas","Sin observaciones para esta etiqueta","Posición"),
 "ru":("Измеренные температуры грунта — несколько глубин","Исходное разрешение / статистика","Временная метка",
       "Только совпадающие опубликованные метки; без предположения об общих интервалах, интерполяции или расчётных температурах.",
       "Температура [°C]","Глубина от поверхности [м]","Скачать исходные измерения","Нет наблюдений на выбранной метке","Позиция наблюдения"),
}
def depth_figures(sensors,frame,label,text=TEXT["en"]):
    import plotly.graph_objects as go
    from .chart_theme import MONTH_COLORS
    series=go.Figure();profile=go.Figure()
    points=depth_points(sensors,frame,label)
    for i,s in enumerate(sensors):
        name=f"{s.depth_m:g} m · {s.code}";color=MONTH_COLORS[i%len(MONTH_COLORS)]
        # Marker-only traces prevent connecting an absent observation or
        # implying interpolation between instruments, depths or timestamps.
        series.add_trace(go.Scattergl(x=frame.index,y=frame[s.code],mode="markers",
             name=name,marker={"size":3,"color":color},connectgaps=False))
        p=points.loc[points.code==s.code]
        if not p.empty:
            profile.add_trace(go.Scatter(x=p.temperature_c,y=p.depth_m,mode="markers",
                 name=name,marker={"size":9,"color":color},customdata=p[["source_reference"]],
                 hovertemplate="%{x:.2f} °C, %{y:g} m<br>%{customdata[0]}<extra></extra>"))
    series.update_layout(xaxis_title=text[2],yaxis_title=text[4])
    profile.update_layout(xaxis_title=text[4],yaxis_title=text[5],title=str(label))
    profile.update_yaxes(autorange="reversed")
    return series,profile

def render_depth_panel(st,fields,labels,render_plot,locale,namespace):
    from .i18n.widgets import localized_selectbox
    from .measured_variable_table import stat
    groups=depth_groups(fields)
    if not groups:return
    t=TEXT.get(locale,TEXT["en"])
    with st.expander(t[0],expanded=False):
        st.caption(t[3])
        active={"en":"Show measured depth profiles","de":"Gemessene Tiefenprofile anzeigen",
                "es":"Mostrar perfiles medidos de profundidad","ru":"Показать измеренные профили по глубинам"}
        if not st.checkbox(active.get(locale,active["en"]),value=False,key=namespace+"_active"):return
        keys=list(groups)
        key=localized_selectbox(st,st.session_state,t[1],keys,key=namespace+"_group",
            format_func=lambda k:k[0]+" · "+stat(groups[k][0].field,locale))
        sensors=groups[key]
        if len(labels)*len(sensors)>200000:
            warning={"en":"Narrow the Data filter: at most 200,000 native plot cells.",
                     "de":"Datenfilter eingrenzen: höchstens 200.000 native Diagrammzellen.",
                     "es":"Reduzca el filtro: máximo 200 000 celdas nativas.",
                     "ru":"Сузьте фильтр данных: не более 200 000 исходных ячеек диаграммы."}
            st.warning(warning.get(locale,warning["en"]));return
        frame=depth_frame(sensors,labels)
        valid=frame.dropna(how="all")
        if valid.empty:st.info(t[7]);return
        if len(valid)<=500:
            stamp=st.selectbox(t[2],list(valid.index),index=len(valid)-1,key=namespace+"_label_"+str(keys.index(key)),
                format_func=str)
        else:
            pos=st.slider(t[8],0,len(valid)-1,len(valid)-1,key=namespace+"_pos_"+str(keys.index(key)))
            stamp=valid.index[pos]
            st.caption(t[2]+": "+str(stamp))
        series,profile=depth_figures(sensors,frame,stamp,t)
        render_plot(series,t[3]);render_plot(profile,t[3])
        st.download_button(t[6],frame.to_csv(index_label="reference_label").encode("utf-8"),
            file_name="measured_ground_depths.csv",mime="text/csv",key=namespace+"_csv")

def field_contract(field,*,check_hourly=False):
    """Capability receipt; chart availability is separate from observation evidence."""
    from .measured_canonical import project,admission
    numeric=field.statistic!="category"
    circular="direction" in field.quantity or field.statistic in ("direction","paired_max_direction")
    if check_hourly:
        policy=admission(field,project(field))
        charts=policy.charts;dims=policy.heatmap_dimensions() if "Heat map" in charts else ()
    else:
        from .measured_canonical import chart_options
        charts=chart_options(field)
        dims=("Year",) if "Heat map" in charts else ()
    return {"code":field.code,"quantity":field.quantity,"unit":field.unit,"statistic":field.statistic,
        "resolution":field.resolution,"calendar":field.calendar,"domain":field_group(field),
        "native_only":field.native_only,"charts":list(charts),"heatmap_dimensions":list(dims),
        "numeric":numeric,"circular":circular,"valid_records":int(field.values.notna().sum()),
        "exact_hourly_possible":False if field.native_only or field.resolution in ("daily","monthly","annual") else None,
        "comparison_mode":"same native source identity" if field.native_only else "reference label comparison; physical equivalence gated separately",
        "cross_provider_identity":not field.native_only,"evidence":field.evidence}
