"""R2.35C: independent measured-source editor in existing Compare Climates."""
import json
import os
import pandas as pd
import plotly.graph_objects as go
from . import measured_comparison as compare
from .i18n import get_locale
from .i18n.widgets import localized_selectbox,localized_radio
from .measured_catalogue import filter_measured_catalogue,resolve_measured_station
from .unified_climate_search import navigation_state
from .unified_catalogue_index import catalogue_identity
from .byte_cache import estimate_bytes,MIB

TEXT={
"en":("Compare climates","Measured climate","Typical-year / existing comparison","Edit comparison slot","Load observations into this slot. The active climate is not replaced.","Add the active measured climate","Remove","At least two loaded slots are required.","No common physical quantity, unit and native resolution. Select matching sources.","Common quantity / resolution","Native source field","Common reference labels","Empirical record frequency","Exact physical differences","Published values by common reference label; equivalent measurement windows or methods are not implied. No difference or ranking is admitted.","Matching qualified intervals and source method; differences use joint valid records only.","No overlapping reference labels.","Source coverage and semantics","Download aligned CSV","Reference slot","Empty","Comparison memory","Source selection","No joint valid observations.","Native data are not reconstructed or interpolated.","Label coverage, not physical duration."),
"de":("Klimavergleich","Gemessenes Klima","Typisches Jahr / bisheriger Vergleich","Vergleichsplatz bearbeiten","Messwerte für diesen Platz laden. Das aktive Klima bleibt unverändert.","Aktives Messklima hinzufügen","Entfernen","Mindestens zwei Plätze müssen geladen sein.","Keine gemeinsame physikalische Größe, Einheit und native Auflösung.","Gemeinsame Größe / Auflösung","Originalparameter","Gemeinsame Bezugszeitpunkte","Empirische Werthäufigkeit","Exakte physikalische Differenzen","Veröffentlichte Werte nach gemeinsamen Bezugszeitpunkten; keine Gleichsetzung von Messfenstern oder Methoden. Keine Differenz oder Rangfolge freigegeben.","Übereinstimmende qualifizierte Intervalle und Quellmethode; Differenzen nur für gemeinsam gültige Werte.","Keine überlappenden Bezugszeitpunkte.","Quellenabdeckung und Semantik","Ausgerichtete CSV herunterladen","Referenzplatz","Leer","Vergleichsspeicher","Quellenauswahl","Keine gemeinsam gültigen Werte.","Keine Rekonstruktion oder Interpolation der Messdaten.","Abdeckung der Bezugszeitpunkte, keine physikalische Dauer."),
"es":("Comparar climas","Clima medido","Año típico / comparación existente","Editar espacio de comparación","Cargar observaciones en este espacio sin sustituir el clima activo.","Añadir clima medido activo","Eliminar","Se requieren al menos dos espacios cargados.","No hay magnitud física, unidad y resolución nativa comunes.","Magnitud / resolución común","Parámetro original","Etiquetas de referencia comunes","Frecuencia empírica de registros","Diferencias físicas exactas","Valores publicados por etiqueta común; no se presupone equivalencia de métodos ni intervalos. No se admiten diferencias ni clasificación.","Intervalos y método de origen cualificados; diferencias solo para registros válidos comunes.","No hay etiquetas de referencia coincidentes.","Cobertura y semántica","Descargar CSV alineado","Espacio de referencia","Vacío","Memoria de comparación","Selección de fuente","No hay observaciones válidas comunes.","No se reconstruyen ni interpolan datos.","Cobertura de etiquetas, no duración física."),
"ru":("Сравнение климатов","Измеренный климат","Типовой год / существующее сравнение","Редактировать позицию сравнения","Загрузите наблюдения в эту позицию. Активный климат не изменяется.","Добавить активный измеренный климат","Удалить","Необходимо загрузить не менее двух позиций.","Нет общей физической величины, единицы и исходного разрешения.","Общая величина / разрешение","Исходный параметр","Общие опорные метки","Эмпирическая частота значений","Точные физические разности","Опубликованные значения по общим меткам; эквивалентность интервалов и методик не предполагается. Разности и ранжирование не допускаются.","Совпадающие квалифицированные интервалы и методика; разности только для совместно действительных записей.","Нет пересекающихся опорных меток.","Покрытие и семантика источников","Скачать согласованный CSV","Опорная позиция","Пусто","Память сравнения","Выбор источника","Нет совместно действительных наблюдений.","Данные не реконструируются и не интерполируются.","Покрытие меток, а не физическая длительность.")}
def labels(state):return TEXT.get(get_locale(state),TEXT["en"])

PROVENANCE={"en":"Source / methodology JSON","de":"Quellen- / Methodik-JSON",
            "es":"JSON de fuentes y metodología","ru":"JSON источников и методики"}
VIEW_LABEL={"en":"Chart type","de":"Diagrammtyp","es":"Tipo de gráfico","ru":"Тип диаграммы"}

def qualification_memory_payload(state,phase):
    """Use the actual ByteLRU.info() schema; no mutation or new cache owner."""
    from .memory_lifecycle import memory_snapshot,PROTECTED_KEYS
    from .byte_cache import cache_inventory
    from .measured_startup import enabled
    names=("r236_public_catalogue_index","r236_public_catalogue_details") if enabled() else ("r235a_public_measured_catalogue",)
    return dict(phase=phase,memory=memory_snapshot(),
        basket_bytes=estimate_bytes(compare.basket(state)),
        slots=list(compare.basket(state)),protected=compare.KEY in PROTECTED_KEYS,
        caches=[x for x in cache_inventory() if x["cache"] in names])

def qualification_enabled():
    return any(os.environ.get(k)=="1" for k in ("IGE_R235C_BROWSER","IGE_R235Q_CLOUD_BROWSER","IGE_R235Q_EPW_BROWSER","IGE_R244E_BROWSER"))

def qualification_memory(st,phase):
    if os.environ.get("IGE_R235Q_CLOUD_BROWSER")!="1":return
    with st.container(key="_r235q_memory_"+phase):
        st.caption(json.dumps(qualification_memory_payload(st.session_state,phase),sort_keys=True))


def render(st,active,render_editor,*,show_editor=True,show_results=True,heading=True):
    state=st.session_state;l=labels(state)
    if heading:st.header(l[0])
    records=compare.basket(state)
    slot=localized_radio(st,state,l[3],compare.slots(state),key="r235c_slot",horizontal=True) if show_editor or active is not None else None
    for k in records:
        a,b=st.columns([5,1])
        e=records.get(k)
        a.write(f"**{k}** · "+(e.name+" · "+e.station if e else l[20]))
        if e and b.button(l[6],key="r235c_remove_"+k):
            compare.remove(state,k);st.rerun()
        if e and e.observation_coverage:
            from .observation_coverage import render as render_coverage
            render_coverage(st,{"r238_observation_coverage":e.observation_coverage},table=False)
    if active is not None and st.button(l[5],key="r235c_add_active"):
        from .measured_memory import operation,analysis_bytes,AdmissionError
        try:
            with operation("Add active measured climate",analysis_bytes(len(active.data),len(active.data.columns)),state=state):
                compare.put(state,slot,compare.entry(active))
            st.rerun()
        except (ValueError,AdmissionError) as exc:st.error(str(exc))
    def accept(dataset):
        compare.put(state,slot,compare.entry(dataset))
    if show_editor:
        with st.expander(l[22],expanded=True):
            st.caption(l[4]);render_editor(slot,accept)
    records=compare.basket(state)
    size=estimate_bytes((records,state.get("comparison_climate_payloads",[])))
    st.caption(f"{l[21]}: {(size or 0)/MIB:.2f} / {compare.BUDGET/MIB:.0f} MiB")
    if qualification_enabled():
        with st.container(key="_r235c_basket_receipt"):
            st.caption(json.dumps({k:{"station":e.station,"fields":[f.code for f in e.fields]} for k,e in records.items()},sort_keys=True))
    qualification_memory(st,"basket")
    if not show_results:return
    render_results(st,records)

def render_results(st,records):
    state=st.session_state;l=labels(state)
    st.caption(l[24])
    if len(records)<2:st.info(l[7]);return
    keys=compare.choices(records)
    if not keys:st.warning(l[8]);return
    def quantity_title(k):
        f=next(f for e in records.values() for f in e.fields if (f.quantity,f.unit,f.resolution)==k)
        return f"{f.native_title or k[0]} [{k[1]}] · {k[2]}"
    key=localized_selectbox(st,state,l[9],keys,key="r235c_quantity",
        format_func=quantity_title)
    selected={}
    for k,e in records.items():
        fields=compare.options(e,key)
        choices=[f.code for f in fields]
        selected[k]=localized_selectbox(st,state,k+" · "+l[10],choices,key="r235c_field_"+k,
            format_func=lambda code:next(f.code+" · "+f.statistic for f in fields if f.code==code))
    result=compare.align(records,selected,key)
    st.caption(l[15] if result["exact"] else l[14])
    st.subheader(l[17]);st.caption(l[25])
    st.dataframe(result["coverage"],hide_index=True,use_container_width=True)
    options=["labels"]
    nominal=any(f.statistic=="category" for f in result["fields"])
    circular="direction" in key[0] or any(f.statistic in ("direction","paired_max_direction") for f in result["fields"])
    if not nominal and not circular:options.append("frequency")
    if result["exact"]:options.append("difference")
    view=localized_selectbox(st,state,VIEW_LABEL.get(get_locale(state),VIEW_LABEL["en"]),options,key="r235c_view",
        format_func=dict(zip(("labels","frequency","difference"),l[11:14])).get)
    if result["common"].empty:st.warning(l[16]);return
    if result["joint"].empty:st.warning(l[23]);return
    fig=go.Figure()
    common=result["common"]
    data=common
    if view=="difference":
        reference=localized_selectbox(st,state,l[19],list(records),key="r235c_reference")
        data=compare.differences(result,reference)
    for k in data:
        if view=="frequency":
            # Use only the same jointly valid labels, not different periods.
            x,y=compare.empirical(result["joint"][k])
        else:x,y=data.index,data[k]
        fig.add_scatter(x=x,y=y,mode="markers" if nominal or circular else "lines+markers" if len(y)<150 else "lines",
            name=k+" · "+records[k].name,connectgaps=False)
    fig.update_layout(title=dict(zip(("labels","frequency","difference"),l[11:14]))[view],
        xaxis_title="%" if view=="frequency" else l[11],yaxis_title=key[1],template="plotly_white")
    if nominal:fig.update_yaxes(type="category",categoryorder="category ascending")
    from .measured_memory import chart_checkpoint
    chart_checkpoint(fig)
    st.plotly_chart(fig,use_container_width=True,key="r235c_plot")
    # Include field identity and original source provenance, no misleading
    # physical equivalence when the result is only aligned by reference label.
    export=common.copy()
    export.columns=[k+"__"+selected[k]+"__"+key[0] for k in common]
    export.attrs.clear()
    st.download_button(l[18],export.to_csv(index_label="reference_label").encode("utf-8"),
       file_name="measured_climate_comparison.csv",mime="text/csv",key="r235c_download")
    st.download_button(PROVENANCE.get(get_locale(state),PROVENANCE["en"]),json.dumps({
       "alignment":"reference_label_intersection","physical_equivalence":result["exact"],
       "quantity":key,"sources":{k:dict(station=e.station,provider=e.provider,collection=e.collection,
        source_reference=e.source_reference,source_field=selected[k]) for k,e in records.items()},
       "coverage":result["coverage"].to_dict(orient="records")},ensure_ascii=False,indent=2).encode("utf-8"),
       file_name="measured_climate_comparison_sources.json",mime="application/json",key="r235c_provenance")
    if qualification_enabled():
        with st.container(key="_r235c_result_receipt"):
            st.caption(json.dumps({"quantity":key,"slots":list(common),"common_labels":len(common),
                "joint_valid":len(result["joint"]),"exact":result["exact"],"view":view},sort_keys=True))
    qualification_memory(st,"plot")

def editor(st,slot,activate,render_filters,render_map):
    from . import measured_public_cache as cache,measured_integration as at,dwd_universal_ui as de,meteoswiss_ui as ch
    state=st.session_state;ns="measured_compare_"+slot
    from . import measured_startup as startup
    snapshot,cache_receipt=startup.browser_snapshot(st)
    if snapshot is None:return
    if os.environ.get("IGE_R235Q_CLOUD_BROWSER")=="1":
        with st.container(key="_r235q_cache"):
            st.caption(json.dumps(cache_receipt,sort_keys=True))
    cats,providers,at_adapter,de_adapter,bundles,errors=cache.restore(snapshot)
    catalog=snapshot["measured"]
    for source,error in errors.items():st.warning(source+": "+error)
    if catalog.empty:return
    choice,countries,datasets=render_filters(catalog,namespace=ns,provider="measured",
        countries=sorted(catalog.country.unique()),datasets=sorted(catalog.dataset.unique()),
        country_key=ns+"_countries",dataset_key=ns+"_datasets",search_admitted_only=True)
    filtered=filter_measured_catalogue(catalog,choice,countries,datasets)
    if filtered.empty:return
    identity=(catalogue_identity(filtered,"measured"),tuple(sorted(countries)),tuple(sorted(datasets)),
              choice["filter"] if choice and choice["kind"]=="filter" else "")
    selection=ns+"_selection";epoch=ns+"_epoch"
    center,zoom,selected,_=navigation_state(state,filtered,choice,namespace=ns,
        filter_identity=identity,id_column="station_group_id",epoch_key=epoch,selection_key=selection)
    provider,sid=resolve_measured_station(filtered,selected,providers=providers)
    row=filtered.loc[filtered.station_group_id.eq(selected)].iloc[0]
    render_map(snapshot["id"],identity,filtered,ns,selection,epoch,selected,center,zoom)
    with st.container(key="_r235c_station_identity"):
        st.caption(selected)
    st.caption(str(row["name"])+" · "+str(row["dataset"]))
    # The same provider request controls, isolated from the active source and
    # every other slot by explicit widget namespaces.
    prefix="r235c_"+slot+"_"
    compare.visit_draft(state,slot,provider,sid)
    if "disk_path" in snapshot:
        try:
            _,_,at_adapter,de_adapter,bundles,_=startup.restore_selected(snapshot,provider)
        except Exception as exc:
            st.warning(str(exc));return
    if provider=="geosphere":at.render_at_controls(st,at_adapter,row,activate,widget_prefix=prefix)
    elif provider=="dwd":de.render_controls(st,de_adapter,sid,activate,widget_prefix=prefix)
    else:ch.render_controls(st,bundles[provider],row,activate,widget_prefix=prefix)
