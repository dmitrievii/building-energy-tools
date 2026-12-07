"""Shared candidate request and native-statistics analysis for calendar datasets.

One existing station browser; no separate provider tab. The guarded analysis
route intentionally admits no hourly physical model or unknown aggregation.
"""
from __future__ import annotations

from datetime import date
import os

import numpy as np
import pandas as pd
import plotly.graph_objects as go

from . import geosphere as geo
from .geosphere_calendar import (DAILY, ANNUAL, CALENDAR_COLLECTIONS,
                                 GeoSphereCalendarAdapter)
from .geosphere_monthly import monthly_parameter_mapping
from .provider_contract import ProviderRegistry, StationKey, ObservationRequest
from .temporal_contract import Resolution
from .byte_cache import bounded_cache, MIB
from .i18n import get_locale
from .i18n.provider import provider_text
from .i18n.widgets import localized_selectbox


ENV = "IGE_R234C_NATIVE_CALENDAR"
SPECS = {s.key.collection:s for s in (DAILY,ANNUAL)}
PAGES = ("Climate File Source","Overview","Time Series and Overlay","Data Quality")
_TEXT = {
    "10min":("10 min","10 min","10 min","10 мин"),
    "hourly":("Hourly","Stündlich","Horario","Часовые"),
    "monthly":("Monthly","Monatlich","Mensual","Месячные"),
    "daily":("Daily","Täglich","Diario","Суточные"),
    "annual":("Annual","Jährlich","Anual","Годовые"),
    "request":("Native calendar observations","Native Kalenderdaten","Observaciones de calendario nativas","Исходные календарные наблюдения"),
    "notice":("Published native statistics; no hourly reconstruction or inferred measurement intervals.",
              "Veröffentlichte Originalstatistiken; keine Stundenrekonstruktion oder abgeleiteten Messintervalle.",
              "Estadísticas originales; sin reconstrucción horaria ni intervalos de medición inferidos.",
              "Исходная статистика поставщика; без восстановления часовых данных и предположений об интервалах измерений."),
    "fields":("Measured variables","Messgrößen","Variables medidas","Измеряемые величины"),
    "flags":("Quality flags","Qualitätskennzeichen","Indicadores de calidad","Флаги качества"),
    "description":("Provider description","Anbieterbeschreibung","Descripción del proveedor","Описание поставщика"),
    "coverage":("Available reference periods","Verfügbare Bezugsperioden","Periodos de referencia disponibles","Доступные опорные периоды"),
    "native_count":("Numeric observations","Numerische Werte","Observaciones numéricas","Числовые наблюдения"),
    "expected":("Selected periods","Ausgewählte Perioden","Periodos seleccionados","Выбранные периоды"),
    "fraction":("Numeric coverage (%)","Numerische Abdeckung (%)","Cobertura numérica (%)","Числовое покрытие (%)"),
    "load":("Load measured GeoSphere interval","Gemessenen GeoSphere-Zeitraum laden","Cargar intervalo medido de GeoSphere","Загрузить измерения GeoSphere"),
    "from":("From date (UTC)","Von Datum (UTC)","Desde (UTC)","С даты (UTC)"),
    "through":("Through date (UTC)","Bis Datum (UTC)","Hasta (UTC)","По дату (UTC)"),
    "from_year":("First year","Erstes Jahr","Primer año","Первый год"),
    "through_year":("Last year","Letztes Jahr","Último año","Последний год"),
    "export":("Download native CSV","Originaldaten als CSV","Descargar CSV original","Скачать исходный CSV"),
    "variable":("Variable","Variable","Variable","Параметр"),
    "unit":("Unit","Einheit","Unidad","Единица"),
    "none":("Select at least one measured variable.","Mindestens eine Messgröße auswählen.","Seleccione al menos una variable.","Выберите хотя бы одну величину."),
    "order":("End must not precede start.","Ende darf nicht vor dem Beginn liegen.","El fin no puede preceder al inicio.","Конец не может предшествовать началу."),
}


def label(state,key):
    locale=str(get_locale(state)).split("-")[0].lower()
    return _TEXT[key][{"en":0,"de":1,"es":2,"ru":3}.get(locale,0)]


def enabled():
    return os.environ.get(ENV)=="1"


def resource_label(state,resource):
    return "GeoSphere — "+label(state,SPECS[resource].key.resolution.value)


@bounded_cache(name="geosphere_calendar_metadata_r234c",max_bytes=12*MIB,max_entries=2,
               ttl=18*60*60,singleflight=True)
def metadata_bundle(resource):
    spec=SPECS[resource]
    adapter=GeoSphereCalendarAdapter()
    meta=adapter.metadata(spec.key)
    return (meta,monthly_parameter_mapping(meta),geo.parse_stations(meta),
            geo.station_catalog(meta),{},geo.parse_parameters(meta))


def _default_dates(spec,station):
    # Station metadata guides defaults, not a per-parameter coverage cutoff.
    today=pd.Timestamp.now(tz="UTC").date()
    low=date.fromisoformat(spec.documented_start)
    high=today if spec.key.resolution==Resolution.DAILY else date(today.year-1,12,31)
    end=pd.to_datetime(station.valid_to,errors="coerce")
    if pd.notna(end):
        default_end=max(low,min(high,end.date()))
    else:
        default_end=high
    start=pd.to_datetime(station.valid_from,errors="coerce")
    recent=(pd.Timestamp(default_end)-pd.DateOffset(years=1 if spec.key.resolution==Resolution.DAILY else 30)).date()
    default_start=max(low,recent,start.date() if pd.notna(start) else low)
    return low,high,min(default_start,default_end),default_end


def render_request(st,resource,station,metadata,activate):
    spec=SPECS[resource]
    state=st.session_state
    text=lambda k:label(state,k)
    st.subheader(text("request"))
    st.caption(text("notice"))
    st.caption(f"{spec.key.collection} · CC BY 4.0 · {spec.doi}")
    params=geo.parse_parameters(metadata)
    physical=tuple(name for name in params if not name.endswith("_flag"))
    prefix=f"r234c_{resource}_{station.station_id}"
    low,high,default_start,default_end=_default_dates(spec,station)
    with st.form(prefix+"_request",clear_on_submit=False):
        a,b=st.columns(2)
        if spec.key.resolution==Resolution.ANNUAL:
            first=int(a.number_input(text("from_year"),min_value=low.year,max_value=high.year,
                                    value=default_start.year,step=1,key=prefix+"_first"))
            last=int(b.number_input(text("through_year"),min_value=low.year,max_value=high.year,
                                   value=default_end.year,step=1,key=prefix+"_last"))
            start=pd.Timestamp(date(first,1,1),tz="UTC")
            stop=pd.Timestamp(date(last+1,1,1),tz="UTC")
        else:
            first=a.date_input(text("from"),min_value=low,max_value=high,value=default_start,key=prefix+"_first")
            last=b.date_input(text("through"),min_value=low,max_value=high,value=default_end,key=prefix+"_last")
            start=pd.Timestamp(first,tz="UTC")
            stop=pd.Timestamp(last,tz="UTC")+pd.Timedelta(days=1)
        # One transactional selection table; flags are matched to selected fields.
        rows=pd.DataFrame([{"Selected":False,"Quality flag":False,"Provider":name,
                           "Variable":params[name].long_name or name,
                           "Unit":params[name].unit,"Description":params[name].description}
                          for name in physical])
        edited=st.data_editor(rows,hide_index=True,use_container_width=True,
            disabled=["Provider","Variable","Unit","Description"],key=prefix+"_fields",
            column_config={"Selected":st.column_config.CheckboxColumn(text("fields")),
                           "Quality flag":st.column_config.CheckboxColumn(text("flags")),
                           "Variable":st.column_config.TextColumn(text("variable")),
                           "Unit":st.column_config.TextColumn(text("unit")),
                           "Description":st.column_config.TextColumn(text("description"))})
        submitted=st.form_submit_button(text("load"),type="primary")
    if not submitted:
        return
    from .geosphere_monthly_request_surface import _submitted_editor_payload
    edited=_submitted_editor_payload(rows,edited,state.get(prefix+"_fields"))
    selected=tuple(edited.loc[edited["Selected"].fillna(False).astype(bool),"Provider"].astype(str))
    if not selected:
        st.warning(text("none"))
        return
    if stop<=start:
        st.error(text("order"))
        return
    flags=tuple(f"{name}_flag" for name in edited.loc[
        edited["Selected"].fillna(False).astype(bool)&edited["Quality flag"].fillna(False).astype(bool),"Provider"]
        if f"{name}_flag" in params and params[f"{name}_flag"].unit.lower().strip()=="code")
    try:
        # Metadata is the exact resource response used by the shared browser.
        def supplied(*,resource_id,timeout_s):
            if resource_id!=resource:
                raise ValueError("Selected resource metadata mismatch")
            return metadata
        adapter=GeoSphereCalendarAdapter(calendar_metadata_loader=supplied)
        registry=ProviderRegistry()
        registry.register(adapter)
        registry.admit(spec.key) # candidate only
        request=ObservationRequest(StationKey(spec.key,str(station.station_id)),
            selected,start.to_pydatetime(),stop.to_pydatetime(),flags)
        from .measured_memory import load
        load(st,text("load"),"geosphere",spec.key.resolution,first if spec.key.resolution!=Resolution.ANNUAL else start.date(),
             last if spec.key.resolution!=Resolution.ANNUAL else (stop-pd.Timedelta(days=1)).date(),
             selected,flags,lambda:registry.fetch_bound(request).dataset,activate)
        st.rerun()
    except Exception as exc:
        st.error(str(exc))


def parameter_metadata(data):
    return data.attrs.get("native_parameter_metadata",data.attrs.get("geosphere_parameter_metadata",{}))


def coverage_table(dataset):
    """Count finite published values against selected UTC reference periods."""
    data=dataset.data
    resolution=data.attrs["canonical_native_resolution"]
    start=pd.Timestamp(data.attrs["canonical_requested_start"])
    if resolution=="monthly":start=start.normalize().replace(day=1)
    stop=pd.Timestamp(data.attrs["canonical_requested_end_exclusive"]) if "canonical_requested_end_exclusive" in data.attrs else (
        pd.Timestamp(data.attrs["canonical_requested_end"]).normalize().replace(day=1)+pd.offsets.MonthBegin(1))
    if resolution=="annual":
        expected=stop.year-start.year
    elif resolution=="monthly":
        expected=(stop.year-start.year)*12+stop.month-start.month
    elif resolution=="daily":
        expected=(stop-start).days
    elif resolution in ("10min","hourly"):
        expected=int((stop-start)/pd.Timedelta(minutes=10 if resolution=="10min" else 60))
    else:
        raise ValueError("Unregistered native resolution")
    if expected<=0:
        raise ValueError("Invalid selected period count")
    rows=[]
    category_columns=set().union(*(data.attrs.get(k,()) for k in ("r242a_native_token_columns","dwd_daily_category_columns","dwd_hourly_category_columns","dwd_10min_category_columns")))
    for native,meta in parameter_metadata(data).items():
        values=pd.to_numeric(data[native],errors="coerce").to_numpy(dtype=float,na_value=np.nan)
        valid=0 if native in category_columns else int(np.isfinite(values).sum())
        if valid>expected:
            raise ValueError("More numeric observations than reference periods")
        rows.append({"Variable":native,"Unit":meta["unit"],"Numeric":valid,
                     "Expected":expected,"Coverage":100*valid/expected})
    return pd.DataFrame(rows)


def render_analysis(legacy,dataset):
    """Native-only route in the existing navigation, with no hourly preparation."""
    st=legacy.st
    state=st.session_state
    text=lambda k:label(state,k)
    from . import sidebar_layout as layout
    from . import measured_science as science
    physical,refused=science.fields(dataset) if science.applicable(dataset) else ({},{})
    permitted=science.pages(physical) if science.applicable(dataset) else PAGES
    pages=tuple(p for p in legacy.NAVIGATION_PAGES if p in permitted)
    if state.get(legacy.NAVIGATION_KEY) not in pages:
        state[legacy.NAVIGATION_KEY]="Overview"
    page=layout.render_navigation(st,pages,getattr(legacy,"_r219_nav_area",None))
    if page=="Climate File Source":
        legacy.render_climate_file_source()
        return
    overlay=getattr(legacy,"render_reference_overlay",None)
    if page=="Time Series and Overlay" and overlay is not None and science.applicable(dataset):
        overlay(dataset,physical)
        return
    # The canonical analytical page owns its controls and export.
    shared=getattr(legacy,"render_measured_domain",None)
    if page in science.PAGES and science.applicable(dataset) and shared is not None:
        shared(dataset,page,physical)
        return
    st.caption(text("notice"))
    if dataset.data.attrs.get("dwd_solar_reference_alignment") == "nearest_hour_approximate":
        st.caption("DWD ST: approximate nearest-hour reference labels; not exact UTC-hour integrals.")
    st.caption(f"{dataset.location.city} · {dataset.provenance.dataset} · {text(dataset.data.attrs['canonical_native_resolution'])}")
    data=dataset.data
    category_columns=set().union(*(data.attrs.get(k,()) for k in ("r242a_native_token_columns","dwd_daily_category_columns","dwd_hourly_category_columns","dwd_10min_category_columns")))
    from .observation_coverage import render as render_coverage
    render_coverage(st,data.attrs,table=page in ("Overview","Data Quality"))
    if page in science.PAGES and science.applicable(dataset):
        shared=getattr(legacy,"render_measured_domain",None)
        if shared is not None:shared(dataset,page,physical)
        else:
            from .measured_science_ui import render_domain
            render_domain(st,dataset,page,physical)
    elif page in ("Overview","Data Quality"):
        table=coverage_table(dataset).rename(columns={
            "Variable":text("variable"),"Unit":text("unit"),"Numeric":text("native_count"),
            "Expected":text("expected"),"Coverage":text("fraction")})
        st.subheader(text("coverage"))
        st.dataframe(table,hide_index=True,use_container_width=True)
        if page=="Data Quality":
            st.caption(dataset.provenance.source_reference)
            st.dataframe(data,use_container_width=True)
            if science.applicable(dataset):
                from .measured_science_ui import render_report
                render_report(st,physical,refused)
    else:
        parameters={c:m for c,m in parameter_metadata(data).items()
                    if c in data and data[c].notna().any()}
        if not parameters:
            st.info(text("notice"));return
        from .i18n import get_locale
        from .measured_variable_table import Row,name as localized_name,field_name
        locale=get_locale(state)
        def series_name(code):
            m=parameters[code];native_id=m.get("native_id",code)
            f=physical.get(native_id)
            if f is not None:return field_name(dataset,f,locale)
            title=m.get("long_name") or code
            provider="geosphere" if dataset.climate_id.startswith("geosphere:") else ""
            return localized_name(Row(native_id,m["unit"],"","provider_defined",title,
                    description_de=title if provider else "",provider=provider),locale)
        native=localized_selectbox(st,state,text("variable"),tuple(parameters),
            key=f"r234c_series_{dataset.climate_id}",
            format_func=lambda code: f"{series_name(code)} [{parameters[code]['unit']}]")
        meta=parameters[native]
        field=physical.get(meta.get("native_id",native))
        shared=getattr(legacy,"render_measured_domain",None)
        if dataset.climate_id.startswith("geosphere:") and field is not None and field.values.notna().any() and shared is not None:
            shared(dataset,science.group_for(field),{field.code:field})
        elif (native in category_columns or
                native=="geosphere_gust_time_native" or native=="zeitx" or
                meta.get("unit") in ("code","bool","hhmm","") or meta.get("code_list_ref")):
            # Raw clock/date/category values are inspectable. Categorical
            # counts are distinct from linear numeric histograms.
            st.dataframe(data[[native]],use_container_width=True)
            if (native in category_columns and native not in data.attrs.get("r242a_native_token_columns",())) or meta.get("unit") in ("code","bool"):
                counts=data[native].dropna().astype(str).value_counts(sort=False).sort_index()
                fig=go.Figure(go.Bar(x=counts.index,y=counts.to_numpy()))
                fig.update_layout(title=series_name(native),xaxis_type="category",
                                  xaxis_title=series_name(native),yaxis_title="Number of observations")
                st.plotly_chart(fig,use_container_width=True)
        else:
            from .observed_plot_range import observed_plot_frame
            plot=observed_plot_frame(data,native)
            fig=go.Figure(go.Scatter(x=plot.index,y=plot[native],mode="markers",
                                     connectgaps=False,name=series_name(native)))
            fig.update_layout(yaxis_title=meta["unit"],title=series_name(native))
            st.plotly_chart(fig,use_container_width=True)
        st.caption(meta["description"])
    render_native_download(st,dataset)


def render_native_download(st,dataset):
    """Common native source export: calendar and fixed-cadence routes."""
    from .exporting import dataframe_to_csv_bytes
    from .i18n import get_locale
    locale=get_locale(st.session_state)
    names={"en":"Download native CSV","de":"Originaldaten als CSV",
           "es":"Descargar CSV original","ru":"Скачать исходный CSV"}
    from .measured_memory import native_download
    native_download(st,dataset.data,names[locale],f"{dataset.climate_id.replace(':','_')}.csv",
        "r243q_native_source_csv",lambda:dataframe_to_csv_bytes(dataset.data))
