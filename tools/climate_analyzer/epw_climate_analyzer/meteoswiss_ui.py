"""R2.33C3: six-network candidate in the existing measured browser.

Official archives, native labels, field-specific scientific operators. One
active canonical dataset owns the source frame. No hourly reconstruction,
fabricated physical interval, or generic EPW page admission.
"""
import hashlib
import json
import pandas as pd
import numpy as np
from .byte_cache import bounded_cache, MIB
from .measured_catalogue import MeasuredProvider
from .meteoswiss_networks import (NETWORKS, collection_metadata, enumerate_network,
    network_catalogue, load_network_period, network_station_id)
from .meteoswiss_registry import reconcile_dictionary, normalize_parameter
from .meteoswiss_network_science import (dictionary_audit, normalize_network_parameter,
    monthly_anomalies, annual_trend)
from .meteoswiss_physics import inventory_windows
from .meteoswiss_scientific import RULES, capability, capability_input, calendar_aggregate
from .climate_model import (ClimateLocation, ClimateProvenance, ClimateTemporalMetadata,
    build_canonical_dataset)
from .i18n import get_locale
from .i18n.widgets import localized_selectbox, localized_multiselect

RESOLUTIONS="thdmy"
NOMINAL_MINUTES={"t":10,"h":60,"d":1440,"m":43200,"y":525600}
LABELS={
"en":("Native resolution","From date (UTC)","Through date (UTC)","Measured variables","Load measured climate data","Download native CSV","Source reference timestamps; no hourly reconstruction.","Select at least one variable.","Published native values","Normalized values","Qualified operator","Native statistics and data coverage","Provider quality not inferred from archive age.","No qualified numerical observations in the selection.","Physical analysis input contract","Native resolution availability"),
"de":("Native Auflösung","Von Datum (UTC)","Bis Datum (UTC)","Messgrößen","Gemessene Klimadaten laden","Originaldaten als CSV","Original-Zeitbezüge; keine Stundenrekonstruktion.","Mindestens eine Messgröße auswählen.","Veröffentlichte Originalwerte","Normierte Werte","Qualifizierter Operator","Originalstatistiken und Datenabdeckung","Anbieterqualität wird nicht aus dem Archivdatum abgeleitet.","Keine qualifizierten numerischen Messwerte in der Auswahl.","Physikalische Eingangsbedingungen","Verfügbare native Auflösungen"),
"es":("Resolución nativa","Desde (UTC)","Hasta (UTC)","Variables medidas","Cargar datos climáticos medidos","Descargar CSV original","Referencias temporales originales; sin reconstrucción horaria.","Seleccione al menos una variable.","Valores originales publicados","Valores normalizados","Operador cualificado","Estadísticas originales y cobertura","No se infiere calidad por la antigüedad del archivo.","No hay observaciones numéricas cualificadas.","Condiciones de entrada física","Resoluciones nativas disponibles"),
"ru":("Исходное разрешение","С даты (UTC)","По дату (UTC)","Измеряемые величины","Загрузить измерения","Скачать исходный CSV","Исходные временные метки; без восстановления часовых данных.","Выберите хотя бы одну величину.","Исходные значения","Нормализованные значения","Квалифицированный оператор","Исходная статистика и покрытие","Качество не определяется возрастом архива.","Нет квалифицированных численных наблюдений.","Условия физических расчётов","Доступные исходные разрешения")}
RES_LABELS={"en":("10 min","Hourly","Daily","Monthly","Annual"),
"de":("10 min","Stündlich","Täglich","Monatlich","Jährlich"),
"es":("10 min","Horario","Diario","Mensual","Anual"),
"ru":("10 мин","Часовые","Суточные","Месячные","Годовые")}
def labels(st):
    locale=str(get_locale(st.session_state)).split("-")[0]
    return LABELS.get(locale,LABELS["en"]),dict(zip(RESOLUTIONS,RES_LABELS.get(locale,RES_LABELS["en"])))

def shared_scope(st):
    locale=str(get_locale(st.session_state)).split("-")[0]
    return {
        "en":"Official GeoSphere Austria and MeteoSwiss station observations. Native resolutions and source identity are preserved.",
        "de":"Offizielle Stationsmessungen von GeoSphere Austria und MeteoSwiss. Native Auflösung und Quellenidentität bleiben erhalten.",
        "es":"Observaciones oficiales de GeoSphere Austria y MeteoSwiss. Se conservan las resoluciones nativas y la identidad de origen.",
        "ru":"Официальные наблюдения GeoSphere Austria и MeteoSwiss. Сохраняются исходное разрешение и идентичность источника."
    }.get(locale,"Official GeoSphere Austria and MeteoSwiss station observations.")

def provider_specs():
    return {n.dataset_key:MeasuredProvider(n.dataset_key,"MeteoSwiss — "+n.label,"CHE",n.dataset_key)
            for n in NETWORKS.values()}

def build_bundle(network,fetch=None):
    n=NETWORKS[network]
    frames,receipts=collection_metadata(n,fetch=fetch)
    items=tuple(enumerate_network(n,fetch=fetch,include_now=False))
    if any(rejected for _,_,rejected in items):
        raise ValueError("Unreconciled archive names")
    catalogue=network_catalogue(n,frames["normalized_stations"],items)
    if catalogue.empty:
        raise ValueError("Empty qualified network catalogue")
    audit=(reconcile_dictionary(frames["parameters"]) if network=="smn" else
           dictionary_audit(network,frames["parameters"]))
    if not audit or any(v["status"] not in ("matched","native_matched") for v in audit.values()):
        raise ValueError("Unreconciled official parameter dictionary")
    return {"network":network,"catalogue":catalogue,"inventory":frames["datainventory"],
        "audit":audit,"assets":{sid:assets for sid,assets,_ in items},
        "metadata_sha256":{role:receipt["sha256"] for role,receipt in receipts.items()}}

# Scope is per session, bounded and lazy; public baseline cache budgets do not change.
@bounded_cache(name="r233c3_swiss_bundles",max_bytes=32*MIB,max_entries=6,
               ttl=18*60*60,resource=True,singleflight=True,scope="session")
def cached_bundle(network):
    return build_bundle(network)

def browser_catalogues(loader=cached_bundle):
    # Independent network failures are explicit; do not hide successful networks.
    # Cache access remains on the session's Streamlit thread.
    catalogues,bundles,errors={},{},{}
    for key,n in NETWORKS.items():
        try:
            bundle=loader(key)
            if bundle["network"]!=key:
                raise ValueError("Network bundle identity mismatch")
            catalogues[n.dataset_key]=bundle["catalogue"]
            bundles[n.dataset_key]=bundle
        except Exception as exc:
            errors[key]=str(exc)
    return catalogues,bundles,errors

def station_context(bundle,station_id):
    n=NETWORKS[bundle["network"]]
    if network_station_id(n,station_id)!=station_id:
        raise ValueError("Station identity must remain canonical")
    rows=bundle["catalogue"].loc[bundle["catalogue"].station_id.eq(station_id)]
    if len(rows)!=1:
        raise ValueError("Station not uniquely admitted")
    assets=bundle["assets"].get(station_id,())
    resolutions=tuple(r for r in n.resolutions if any(a.resolution==r and a.lifecycle!="now" for a in assets))
    windows=inventory_windows(bundle["inventory"],station_id)
    return rows.iloc[0],assets,resolutions,windows

def variables_for(bundle,windows,resolution):
    return {code:row for code,row in bundle["audit"].items()
        if row["resolution"]==resolution and row["status"] in ("matched","native_matched") and windows.get(code)}

def reference_dates(variables,windows):
    spans=[window for code in variables for window in windows[code]]
    if not spans:
        raise ValueError("No inventory windows for this native resolution")
    today=pd.Timestamp.now(tz="UTC").normalize()
    lo=min(x[0] for x in spans).date()
    hi=min(today,max(x[1] if x[1] is not None else today for x in spans)).date()
    if hi<lo:
        raise ValueError("Invalid source inventory date range")
    return lo,hi

def normalize_field(raw,network,code,audit,windows):
    if network=="smn":
        out=normalize_parameter(raw,code,audit,windows)
        # SMN's published calendar precipitation labels have no established
        # physical measurement boundary. Never route them to interval engines.
        if out.attrs.get("timing")=="provider_calendar_precipitation":
            out["start"]=pd.NaT;out["end"]=pd.NaT;out["hours"]=np.nan
        out.attrs.update(network=network,series_kind="original",calendar=NETWORKS[network].calendar)
        return out
    return normalize_network_parameter(raw,code,audit,windows)

def load_dataset(bundle,station_id,resolution,first,last,selected,*,fetch=None):
    n=NETWORKS[bundle["network"]]
    station,assets,resolutions,windows=station_context(bundle,station_id)
    variables=variables_for(bundle,windows,resolution)
    selected=tuple(selected)
    if resolution not in resolutions or not selected or len(set(selected))!=len(selected) or not set(selected)<=set(variables):
        raise ValueError("Invalid committed native resolution or variables")
    lo=pd.Timestamp(first,tz="UTC");hi=pd.Timestamp(last,tz="UTC")+pd.Timedelta(days=1)-pd.Timedelta(seconds=1)
    if hi<lo:
        raise ValueError("Reversed native reference range")
    raw=load_network_period(n,assets,station_id,resolution,lo,hi,fetch=fetch)
    if raw.attrs.get("station_id")!=station_id or raw.attrs.get("network")!=n.key:
        raise ValueError("Source identity mismatch")
    # Inventory and dictionary already admitted every requested code.
    # A missing optional observation column is distinct from invalid archive
    # identity/schema. Preserve it as missing on existing reference labels.
    # Mixed archive schema/identity and overlap conflicts still fail upstream.
    absent=tuple(c for c in selected if c not in raw.columns)
    frame=raw.reindex(columns=list(selected)).copy()
    frame.attrs.update(raw.attrs)
    # The unselected archive columns are not needed after the exact projection.
    del raw
    from .observation_coverage import attach
    attach(frame, ((c,c) for c in selected), resolution,lo,hi+pd.Timedelta(seconds=1),
           absent_columns=absent, allow_native_text=True, calendar=n.calendar)
    audits={k:variables[k] for k in selected}
    selected_windows={k:windows[k] for k in selected}
    from .measured_memory import checkpoint
    diagnostics=[];normalized={}
    for code in selected:
        if code in absent:
            diagnostics.append({"code":code,"raw_nonmissing":0,"normalized_nonmissing":0,
                "status":"not_returned","unit":audits[code]["unit"],"reason":"No source column in returned archives"})
            continue
        try:
            checkpoint("MeteoSwiss field normalization",16*1024**2+len(frame)*112)
            v=normalize_field(frame,n.key,code,audits,selected_windows)
            diagnostics.append({"code":code,"raw_nonmissing":int(frame[code].notna().sum()),
                "normalized_nonmissing":int(v.value.notna().sum()),"status":audits[code]["status"],
                "unit":v.attrs.get("unit"),"reason":""})
            compact=capability_input(v)
            if compact is not None:normalized[code]=compact
            # Retain no full normalized intermediate beyond this audit.
            del v,compact
        except ValueError as exc:
            diagnostics.append({"code":code,"raw_nonmissing":int(frame[code].notna().sum()),
                "normalized_nonmissing":0,"status":"refused","unit":audits[code]["unit"],"reason":str(exc)})
    # A rejected physical mapping may still be inspected as original native
    # source values. All-empty raw requests are refused.
    if not frame.notna().any().any():
        raise ValueError("No observations in selected source fields")
    capability_report={}
    for analysis in RULES:
        ok,reason=capability(analysis,normalized)
        capability_report[analysis]={"eligible_inputs":bool(ok),"reason":reason}
    normalized.clear()
    frame.attrs.update(r233c3_native_only=True,network=n.key,series_kind=n.series_kind,
        resolution=resolution,calendar=n.calendar,source_parameter_audit=audits,
        inventory_windows=selected_windows,metadata_sha256=bundle["metadata_sha256"],
        diagnostics=diagnostics,capabilities=capability_report,
        measurement_bounds_known=False,provider_quality="unknown",
        r235_hf1_quality={"requested":(),"retained":(),"status":"separate_flag_not_established"},
        canonical_native_resolution=resolution,nominal_cadence_minutes=NOMINAL_MINUTES[resolution])
    manifest=frame.attrs.get("archive_manifest",[])
    digest=hashlib.sha256(json.dumps([n.key,station_id,resolution,str(lo),str(hi),selected,manifest],
        default=str,sort_keys=True).encode()).hexdigest()[:20]
    location=ClimateLocation(float(station.latitude),float(station.longitude),
        float(station.elevation_m) if pd.notna(station.get("elevation_m")) else None,
        str(station["name"]),str(station.get("region","")),"CHE",station_id)
    return build_canonical_dataset(climate_id=f"meteoswiss:{n.key}:{station_id}:{resolution}:{digest}",
        display_name=f"MeteoSwiss — {n.label} — {station['name']}",data=frame,location=location,
        temporal=ClimateTemporalMetadata(NOMINAL_MINUTES[resolution],"historical","UTC","unknown",
             tuple(sorted(set(frame.index.year)))),
        provenance=ClimateProvenance("MeteoSwiss",n.collection,"CSV","Source: MeteoSwiss",
             source_reference="; ".join(x["url"] for x in manifest),provider_station_id=station_id,
             retrieval_time_utc=pd.Timestamp.now(tz="UTC").isoformat(),
             notes=("Native reference labels; nominal cadence is not a measurement duration.",)))

def prefix(network,station):
    return f"r233c3_{network}_{station}"

def render_details(st,bundle,row):
    n=NETWORKS[bundle["network"]];sid=str(row.station_id)
    label,res_names=labels(st)
    st.markdown("#### "+str(row["name"]))
    with st.container(key="_r231_geosphere_station_receipt"):
        st.caption("ID: "+sid)
    with st.container(key="_r233c3_station_identity"):
        st.caption(n.dataset_key+":"+sid)
    st.caption("CHE · MeteoSwiss — "+n.label)
    st.caption(f"{row.latitude:.5f}, {row.longitude:.5f}")
    st.caption(label[15]+": "+", ".join(res_names[r] for r in row.native_resolutions))
    st.caption(n.series_kind+" · "+n.calendar)

def render_controls(st,bundle,row,activate,*,widget_prefix=""):
    n=NETWORKS[bundle["network"]];sid=str(row.station_id)
    _,_,resolutions,windows=station_context(bundle,sid)
    label,res_names=labels(st);state=st.session_state;key=widget_prefix+prefix(n.key,sid)
    if not resolutions:
        st.warning(label[13]);return
    res=localized_selectbox(st,state,label[0],resolutions,key=key+"_resolution",
        index=resolutions.index("h") if "h" in resolutions else 0,format_func=res_names.get)
    variables=variables_for(bundle,windows,res)
    from .measured_service import qualification_receipts
    if qualification_receipts():
        with st.container(key=widget_prefix+"_r233c3_selected_resolution"):
            st.caption(n.dataset_key+":"+sid+":"+res)
    if not variables:
        st.warning(label[13]);return
    low,high=reference_dates(variables,windows)
    default_start=max(low,(pd.Timestamp(high)-pd.DateOffset(years=30 if res=="y" else 1)).date())
    k=key+"_"+res
    from .measured_session import date_control
    a,b=st.columns(2)
    first=date_control(a,state,label[1],default_start,min_value=low,max_value=high,key=k+"_from")
    last=date_control(b,state,label[2],high,min_value=low,max_value=high,key=k+"_through")
    from .measured_variable_table import render_request_table,swiss_rows
    from .measured_parameter_order import swiss_availability
    rows=swiss_rows(n.key,variables)
    selected,flags=render_request_table(st,rows,k,first,last,
        availability=swiss_availability(rows,windows,first,last),
        source_details=(n.dataset_key+":"+sid+":"+res,label[6],label[12]))
    if st.button(label[4],type="primary",key=k+"_load"):
        if not selected:
            st.warning(label[7]);return
        try:
            from .measured_memory import load
            load(st,label[4],"meteoswiss",res,first,last,selected,flags,
                lambda:load_dataset(bundle,sid,res,first,last,selected),activate)
            st.rerun()
        except Exception as exc:
            st.error(str(exc))

PAGES=("Climate File Source","Overview","Time Series and Overlay","Data Quality")
def render_analysis(st,dataset,render_source,nav_area=None,*,render_measured_domain=None,render_reference_overlay=None):
    from .sidebar_layout import render_navigation
    import plotly.graph_objects as go
    state=st.session_state;label,_=labels(st);f=dataset.data
    from . import measured_science as science
    physical,refused=science.fields(dataset) if science.applicable(dataset) else ({},{})
    page=render_navigation(st,science.pages(physical) if science.applicable(dataset) else PAGES,nav_area)
    if page=="Climate File Source":
        render_source();return
    if page=="Time Series and Overlay" and render_reference_overlay is not None and science.applicable(dataset):
        render_reference_overlay(dataset,physical)
        return
    if page in science.PAGES and science.applicable(dataset) and render_measured_domain is not None:
        render_measured_domain(dataset,page,physical)
        return
    st.header(dataset.display_name)
    from .observation_coverage import render as render_coverage
    render_coverage(st,dataset.data.attrs,table=page in ("Overview","Data Quality"))
    st.caption(label[6]);st.caption(label[12])
    n=f.attrs["network"];res=f.attrs["resolution"];sid=dataset.location.station_id
    audit=f.attrs["source_parameter_audit"];windows=f.attrs["inventory_windows"]
    st.caption(f"{n} · {sid} · {res} · {dataset.start.isoformat()} … {dataset.end.isoformat()}")
    from .measured_memory import native_download
    native_download(st,f,label[5],f"meteoswiss_{n}_{sid}_{res}.csv","r233c3_native_download",
        lambda:f.to_csv(index_label="reference_timestamp_utc").encode("utf-8"))
    if page in science.PAGES and science.applicable(dataset):
        if render_measured_domain is not None:render_measured_domain(dataset,page,physical)
        else:
            from .measured_science_ui import render_domain
            render_domain(st,dataset,page,physical)
        return
    if page in ("Overview","Data Quality"):
        st.subheader(label[11])
        st.dataframe(pd.DataFrame(f.attrs["diagnostics"]),hide_index=True,use_container_width=True)
        if page=="Data Quality":
            st.dataframe(pd.DataFrame(f.attrs.get("archive_manifest",[])),hide_index=True,use_container_width=True)
            st.json(f.attrs["metadata_sha256"])
            st.subheader(label[14])
            st.dataframe(pd.DataFrame([{"Analysis":k,**v} for k,v in f.attrs["capabilities"].items()]),
                hide_index=True,use_container_width=True)
            if science.applicable(dataset):
                from .measured_science_ui import render_report
                render_report(st,physical,refused)
            return
    available=[c for c in f.columns if f[c].notna().any()]
    if not available:
        st.info(label[13]);return
    code=localized_selectbox(st,state,label[3],available,key="r233c3_analysis_"+dataset.climate_id,
        format_func=lambda c:f"{c} [{audit[c]['unit']}]")
    y=f[code]
    fig=go.Figure(go.Scatter(x=f.index,y=y,mode="lines+markers" if len(y)<300 else "lines",
        connectgaps=False,name=code))
    fig.update_layout(xaxis_title="UTC",yaxis_title=audit[code]["unit"],title=label[8])
    st.plotly_chart(fig,use_container_width=True)
    try:
        norm=normalize_field(f,n,code,audit,windows)
    except ValueError as exc:
        st.warning(str(exc));return
    if not norm.value.notna().any():
        st.warning(label[13]);return
    st.caption(label[9]+" · "+str(norm.attrs.get("statistic"))+" · "+str(norm.attrs.get("unit")))
    st.dataframe(norm[["value","validation"]].head(1000),use_container_width=True)
    if norm.attrs.get("native_only"):
        return
    # Explicit, existing qualified operators only. Never infer alignment,
    # monthly completeness, or a finer resolution from published labels.
    options=["Native"]
    stat=norm.attrs.get("statistic");timing=norm.attrs.get("timing")
    if stat in ("mean","sum","min","max","energy_from_mean") and timing!="provider_calendar_precipitation":
        options += [target for target,rank in (("day",2),("month",3),("season",3),("year",4))
                    if RESOLUTIONS.index(res)<=rank]
    if n in ("nbcn","nbcn-precip") and norm.attrs.get("quantity") in ("dry_bulb_temperature_c","total_precipitation_mm"):
        if res=="m":options.append("1991–2020 monthly anomalies")
        if res=="y":options.append("Annual trend")
    if len(options)==1:return
    op=localized_selectbox(st,state,label[10],options,key="r233c3_operator_"+dataset.climate_id+"_"+code)
    if op=="Native":return
    try:
        if op=="1991–2020 monthly anomalies":
            result=monthly_anomalies(norm)
            st.line_chart(result[["anomaly"]])
        elif op=="Annual trend":
            result=annual_trend(norm,start_year=int(norm.index.year.min()),end_year=int(norm.index.year.max()))
            st.json(result)
        else:
            result=calendar_aggregate(norm,op,day_offset_hours=6 if timing=="precipitation_day" else 0)
            st.line_chart(result[["value"]])
            st.dataframe(result,use_container_width=True)
    except ValueError as exc:
        st.warning(str(exc))
