"""R2.44E — one comparison workspace and joint admission budget.

EPW payloads and measured compact fields retain their qualified storage
contracts. Neither is converted to the other's calendar. Mixed comparison
uses independent empirical record distributions, never a date join, physical
difference, annual weather reconstruction or cross-source ranking.
"""
from io import BytesIO
import numpy as np
import pandas as pd
from .byte_cache import estimate_bytes,MIB
from . import measured_comparison as measured
from .i18n import get_locale
from .i18n.widgets import localized_radio,localized_selectbox

TEXT={
"en":("Comparison basket","Add source","EPW / typical year","Measured climate","Clear basket","Loaded sources","At least two loaded climates are required.","Independent empirical distributions","Typical-year EPW and historical observations retain different calendars, sampling and statistics. Curves use each source's own valid records; no paired timestamps, physical differences or ranking.","No common admitted quantity, unit and resolution. Mixed comparison supports hourly and qualified calendar summaries; 10-minute records must not be silently resampled.","Source","Basis","Records","Valid records","First label","Last label","Download independent records","EPW hourly sample","EPW mean of complete hourly period","EPW sum of complete hourly period","Mixed comparison — descriptive only"),
"de":("Vergleichskorb","Quelle hinzufügen","EPW / typisches Jahr","Gemessenes Klima","Korb leeren","Geladene Quellen","Mindestens zwei geladene Klimate erforderlich.","Unabhängige empirische Verteilungen","EPW-Typjahr und historische Messungen behalten unterschiedliche Kalender, Stichproben und Statistiken. Jede Kurve nutzt eigene gültige Werte; keine Zeitpaarung, physikalische Differenz oder Rangfolge.","Keine gemeinsame freigegebene Größe, Einheit und Auflösung. Gemischt: Stundenwerte und qualifizierte Kalenderwerte; keine stille Umrechnung von 10-Minuten-Daten.","Quelle","Basis","Werte","Gültige Werte","Erste Zeitmarke","Letzte Zeitmarke","Unabhängige Werte herunterladen","EPW-Stundenwert","EPW-Mittel vollständiger Stundenperiode","EPW-Summe vollständiger Stundenperiode","Gemischter Vergleich — nur deskriptiv"),
"es":("Cesta de comparación","Añadir fuente","EPW / año típico","Clima medido","Vaciar cesta","Fuentes cargadas","Se requieren al menos dos climas cargados.","Distribuciones empíricas independientes","EPW típico y observaciones históricas conservan calendarios, muestras y estadísticas distintos. Cada curva usa sus registros válidos; sin emparejamiento temporal, diferencias físicas ni clasificación.","No hay magnitud, unidad y resolución admitidas en común. Comparación mixta horaria y de períodos calificados; no se remuestrean datos de 10 minutos.","Fuente","Base","Registros","Válidos","Primera etiqueta","Última etiqueta","Descargar registros independientes","Muestra horaria EPW","Media EPW del período horario completo","Suma EPW del período horario completo","Comparación mixta — solo descriptiva"),
"ru":("Корзина сравнения","Добавить источник","EPW / типовой год","Измеренный климат","Очистить корзину","Загруженные источники","Необходимо не менее двух загруженных климатов.","Независимые эмпирические распределения","Типовой EPW и исторические наблюдения сохраняют разные календари, выборки и статистики. Каждая кривая использует собственные действительные записи; без совмещения дат, физических разностей и ранжирования.","Нет общей допустимой величины, единицы и разрешения. Допускаются часовые и квалифицированные календарные данные; без скрытой агрегации 10-минутных наблюдений.","Источник","Основа","Записи","Действительные записи","Первая метка","Последняя метка","Скачать независимые наблюдения","Часовое значение EPW","Среднее EPW за полный период","Сумма EPW за полный период","Смешанное сравнение — описательное"),
}
def labels(state):return TEXT.get(get_locale(state),TEXT["en"])

def generated_product(state,active):
    from .engine_application import EngineProduct
    from .engine_analysis import is_engine_dataset
    product=state.get("ige_engine_completed_product")
    if (active is not None and isinstance(product,EngineProduct)
            and product.dataset is active and is_engine_dataset(active)
            and isinstance(product.files.get("climate.epw"),bytes)):
        return product
    return None

def generated_payloads(state,active):
    from hashlib import sha256
    product=generated_product(state,active)
    if product is None:return []
    body=product.files["climate.epw"]
    label=active.display_name
    source="Generated scenario EPW | "+str(product.report.get("product_kind","engine"))+" | "+label
    if product.report.get("product_kind")=="F27_QUICK_FUTURE":
        source+=" | temperature-only; RH retained; radiation and wind inherited"
    result=[{"climate_id":"generated-"+sha256(body).hexdigest(),"name":"generated-"+sha256(body).hexdigest()[:16]+".epw","display_name":label,"payload":body,"source":source}]
    base=product.files.get("source_packets/selected_base.epw")
    if isinstance(base,bytes):
        h=sha256(base).hexdigest()
        result.insert(0,{"climate_id":"base-"+h,"name":"base-"+h[:16]+".epw","display_name":label+" · original base","payload":base,"source":"Original selected base EPW | "+h})
    return result

def add_generated(state,active):
    candidates=generated_payloads(state,active)
    if not candidates:raise ValueError("No matching generated EPW package.")
    payloads=list(state.get("comparison_climate_payloads",[]))
    for candidate in candidates:
        if not any(x.get("payload")==candidate["payload"] for x in payloads):
            payloads.append(candidate)
    admit_payloads(state,payloads)
    state["comparison_climate_payloads"]=payloads

def navigation_available(state,active_file=None,active_canonical=None):
    if active_file is not None:return True
    if generated_product(state,active_canonical) is not None:return True
    if active_canonical is not None and str(getattr(active_canonical,"climate_id","")).startswith(("geosphere:","dwd:","meteoswiss:")):return True
    # Retained comparison operands are not an active climate source.
    # Keep the basket intact, but do not admit analytical navigation.
    return False

def admit_payloads(state,payloads,budget=measured.BUDGET):
    size=estimate_bytes((payloads,measured.basket(state)))
    if size is None or size>budget:
        raise ValueError("Comparison memory admission refused; remove sources or reduce the measured interval.")
    return size

def working_bytes(state):
    from .measured_memory import analysis_bytes
    records=measured.basket(state)
    return (32*MIB+sum(analysis_bytes(max((len(f.values) for f in e.fields),default=0),len(e.fields)) for e in records.values())
            +len(state.get("comparison_climate_payloads",[]))*12*MIB)

def render_manager(st,active_file,active,epw_editor,measured_editor):
    from . import measured_comparison_ui as ui
    state=st.session_state;t=labels(state)
    st.subheader(t[0])
    payloads=state.get("comparison_climate_payloads",[])
    records=measured.basket(state)
    st.caption(f"{t[5]}: {len(payloads)+len(records)}")
    if st.button(t[4],key="r244e_clear_basket"):
        state.pop("comparison_climate_payloads",None);state.pop(measured.KEY,None)
        st.rerun()
    generated=generated_product(state,active)
    if generated is not None:
        button_label={"en":"Add generated climate and original base (if available)","ru":"Добавить сгенерированный климат и исходный EPW (если доступен)","de":"Generiertes Klima und ursprüngliche EPW hinzufügen (falls verfügbar)","es":"Añadir clima generado y EPW original (si está disponible)"}.get(get_locale(state),"Add generated climate and original base (if available)")
        if st.button(button_label,key="ige_generated_compare_add"):
            try:add_generated(state,active)
            except ValueError as exc:st.error(str(exc))
            else:st.rerun()
    # Only the selected catalogue mounts. Both stored source types remain
    # visible and removable, regardless of which catalogue is being used.
    mode=localized_radio(st,state,t[1],["epw","measured"],key="r235c_mode",index=0 if active_file is not None or generated is not None else 1,
        horizontal=True,format_func=lambda x:t[2] if x=="epw" else t[3])
    epw_editor(active_file,show_editor=mode=="epw",unified=True)
    admitted_active=active if str(getattr(active,"climate_id","")).startswith(("geosphere:","dwd:","meteoswiss:")) else None
    ui.render(st,admitted_active,measured_editor,show_editor=mode=="measured",show_results=False,heading=False)
    payloads=state.get("comparison_climate_payloads",[])
    records=measured.basket(state)
    if len(payloads)+len(records)<2:st.info(t[6])
    elif records:
        # Keep the existing measured workspace behavior: its live result is
        # visible below the editor as well as on the dedicated analysis tab.
        render_analysis(st,payloads,records)

# Explicit EPW record semantics, not generic guessed quantity aggregation.
SCALARS=frozenset(("dry_bulb_temperature_c","dew_point_temperature_c","relative_humidity_pct",
    "atmospheric_station_pressure_pa","wind_speed_m_s","total_sky_cover_tenths","snow_depth_cm"))
ENERGY=frozenset(("global_horizontal_radiation_wh_m2","diffuse_horizontal_radiation_wh_m2","direct_normal_radiation_wh_m2"))
MEANS=frozenset(("mean","provider_mean","provider_reference_value","sample","mean_of_daily_means",
                 "scheduled_sample_mean","midrange_extrema"))
RESOLUTIONS=("hourly","daily","monthly","annual")

def admissible_field(f):
    if f.resolution not in RESOLUTIONS:return False
    if f.quantity in SCALARS:
        return f.statistic in (MEANS if f.resolution=="hourly" else MEANS-{"sample","provider_reference_value"})
    return f.quantity in ENERGY and f.statistic=="sum"

def epw_values(frame,key):
    from .climate_model import CANONICAL_VARIABLES
    q,unit,res=key
    if res not in RESOLUTIONS or q not in SCALARS|ENERGY or q not in frame or q not in CANONICAL_VARIABLES:
        return None
    if CANONICAL_VARIABLES[q].unit!=unit:return None
    v=pd.to_numeric(frame[q],errors="coerce").astype(float)
    v=v.where(np.isfinite(v))
    idx=pd.DatetimeIndex(v.index)
    if idx.empty or idx.has_duplicates or idx.hasnans or not idx.is_monotonic_increasing or idx.tz is not None:
        return None
    if not idx.equals(pd.date_range(idx[0],periods=len(idx),freq="h",name=idx.name)) or idx[0]!=idx[0].floor("h"):
        return None
    if res=="hourly":return v
    # Only complete periods in the synthetic EPW local-standard-time calendar.
    freq={"daily":"D","monthly":"MS","annual":"YS"}[res]
    offset={"daily":pd.DateOffset(days=1),"monthly":pd.DateOffset(months=1),"annual":pd.DateOffset(years=1)}[res]
    grouped=v.resample(freq)
    counts=grouped.count()
    expected=pd.Series([(stamp+offset-stamp).total_seconds()/3600 for stamp in counts.index],index=counts.index)
    values=grouped.sum(min_count=1) if q in ENERGY else grouped.mean()
    return values.where(counts.eq(expected))

def mixed_choices(frames,records):
    if not frames or not records:return ()
    result=[]
    keys=measured.choices(records) if len(records)>1 else sorted({(f.quantity,f.unit,f.resolution) for e in records.values() for f in e.fields})
    for key in keys:
        if not all(any(admissible_field(f) and f.values.notna().any() for f in measured.options(e,key)) for e in records.values()):continue
        if all((v:=epw_values(frame,key)) is not None and v.notna().any() for frame in frames.values()):
            result.append(key)
    return tuple(result)

def independent_records(frames,records,selected,key):
    if key not in mixed_choices(frames,records):raise ValueError("Incompatible mixed comparison selection")
    result=[]
    for k,frame in frames.items():
        v=epw_values(frame,key)
        basis="epw_hourly" if key[2]=="hourly" else "epw_sum" if key[0] in ENERGY else "epw_mean"
        result.append((k,basis,v))
    for k,e in records.items():
        fields=[f for f in measured.options(e,key) if admissible_field(f) and f.code==selected[k]]
        if len(fields)!=1:raise ValueError("Invalid or ambiguous measured field")
        f=fields[0]
        v=pd.to_numeric(f.values,errors="coerce").astype(float)
        result.append((k,f.code+" · "+f.statistic,v.where(np.isfinite(v))))
    return result

def render_analysis(st,payloads,records):
    from .measured_memory import operation,AdmissionError
    try:
        with operation("Universal climate comparison",working_bytes(st.session_state),state=st.session_state):
            return _render_analysis(st,payloads,records)
    except AdmissionError as exc:st.warning(str(exc))

def _render_analysis(st,payloads,records):
    from . import measured_comparison_ui as ui
    if not payloads:
        ui.render_results(st,records);return
    state=st.session_state;t=labels(state)
    if len(payloads)+len(records)<2:st.info(t[6]);return
    from .epw_parser import parse_epw
    from .measured_memory import checkpoint,chart_checkpoint
    import json
    from .measured_variable_table import Row,name
    import plotly.graph_objects as go
    checkpoint("Mixed EPW parsing",32*MIB+len(payloads)*12*MIB)
    frames={};names={};provenance={}
    for p in payloads:
        k="EPW:"+str(p["climate_id"])
        try:frames[k]=parse_epw(BytesIO(p["payload"])).data
        except (ValueError,TypeError) as exc:st.error(str(exc));return
        names[k]=p.get("display_name",p["name"])
        provenance[k]=p.get("source","")
    for k,e in records.items():names[k]=e.name;provenance[k]=e.source_reference
    keys=mixed_choices(frames,records)
    st.subheader(t[20]);st.caption(t[8])
    if not keys:st.warning(t[9]);return
    locale=get_locale(state)
    key=localized_selectbox(st,state,ui.labels(state)[9],keys,key="r244e_quantity",
        format_func=lambda k:f"{name(Row(k[0],k[1],k[0],'',k[0]),locale)} [{k[1]}] · {k[2]}")
    selected={}
    for k,e in records.items():
        fields=[f for f in measured.options(e,key) if admissible_field(f)]
        selected[k]=localized_selectbox(st,state,e.name+" · "+ui.labels(state)[10],[f.code for f in fields],
            key="r244e_field_"+k,format_func=lambda c:next(f.code+" · "+f.statistic for f in fields if f.code==c))
    data=independent_records(frames,records,selected,key)
    checkpoint("Mixed comparison plot",24*MIB+sum(len(v) for _,_,v in data)*192)
    fig=go.Figure();coverage=[]
    basis_labels=dict(zip(("epw_hourly","epw_mean","epw_sum"),t[17:20]))
    for k,basis,v in data:
        x,y=measured.empirical(v)
        text=basis_labels.get(basis,basis)
        fig.add_scatter(x=x,y=y,mode="markers" if len(y)<=12 else "lines",
            name=names[k]+" · "+text,connectgaps=False)
        valid=v.dropna()
        coverage.append({t[10]:names[k],t[11]:text,t[12]:len(v),t[13]:len(valid),
            t[14]:str(valid.index.min()),t[15]:str(valid.index.max())})
    fig.update_layout(title=t[7],xaxis_title="%",yaxis_title=key[1],template="plotly_white")
    chart_checkpoint(fig)
    st.plotly_chart(fig,use_container_width=True,key="r244e_mixed_plot")
    st.dataframe(pd.DataFrame(coverage),hide_index=True,use_container_width=True)
    # Long-form source-local export, never a joined timestamp axis. Large
    # exports are explicitly prepared; provenance is stored once per source.
    n=sum(len(v) for _,_,v in data)
    if n*320<=8*MIB or st.button(t[16],key="r244e_prepare_export"):
        checkpoint("Mixed comparison export",24*MIB+n*640)
        export=independent_export(data,frames,key)
        payload=export.to_csv(index=False).encode("utf-8")
        checkpoint("Mixed CSV download buffer",len(payload)*2+8*MIB)
        st.download_button(t[16],payload,file_name="mixed_climate_comparison.csv",
            mime="text/csv",key="r244e_download",on_click="ignore")
    st.download_button(ui.PROVENANCE.get(locale,ui.PROVENANCE["en"]),json.dumps({
        "alignment":"none_independent_source_records","physical_equivalence":False,
        "quantity":key,"sources":{k:{"name":names[k],"source_reference":provenance[k],
        "basis":basis,"time_kind":"epw_typical_local_label" if k in frames else "historical_reference_label"}
        for k,basis,_ in data}},ensure_ascii=False,indent=2).encode("utf-8"),
        file_name="mixed_climate_comparison_sources.json",mime="application/json",key="r244e_provenance")
    if ui.qualification_enabled():
        with st.container(key="_r244e_mixed_receipt"):
            st.caption(json.dumps({"quantity":key,"source_count":len(data),"alignment":"none",
                "physical_equivalence":False,"rows":{k:len(v) for k,_,v in data}},sort_keys=True))

def independent_export(data,frames,key):
    return pd.concat([pd.DataFrame({"source_id":k,"basis":basis,
        "time_kind":"epw_typical_local_label" if k in frames else "historical_reference_label",
        "source_label":v.index.astype(str),"value":v.to_numpy(),"quantity":key[0],
        "unit":key[1],"resolution":key[2]}) for k,basis,v in data],ignore_index=True)

