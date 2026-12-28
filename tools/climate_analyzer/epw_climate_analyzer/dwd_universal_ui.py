"""Candidate DWD binding to the shared measured catalogue and native diagnostics."""
from datetime import date
from dataclasses import replace
import pandas as pd

from .byte_cache import bounded_cache, MIB
from .dwd_provider import DWDProviderAdapter, COLLECTIONS, FIXED, _canonical_unit
from . import dwd_calendar as kl
from .provider_contract import StationKey, ObservationRequest, ProviderRegistry
from .temporal_contract import Resolution
from .i18n.widgets import localized_selectbox, localized_multiselect
from .i18n import get_locale

_LABELS={
    "en":("Native resolution","From date","Through date","Measured variables","Load measured climate data","Archive coverage is not verified observation coverage. Report quality codes are optional in the retained dataset.","Provider statistics and historical reference labels; no hourly reconstruction.","Select at least one variable."),
    "de":("Native Auflösung","Von Datum","Bis Datum","Messgrößen","Gemessene Klimadaten laden","Archivzeitraum ist keine bestätigte Messwertabdeckung. Qualitätskennzeichen sind optional.","Originalstatistiken und historische Zeitbezüge; keine Stundenrekonstruktion.","Mindestens eine Messgröße auswählen."),
    "es":("Resolución nativa","Desde","Hasta","Variables medidas","Cargar datos climáticos medidos","La cobertura del archivo no garantiza observaciones. Los indicadores de calidad son opcionales.","Estadísticas originales y referencias históricas; sin reconstrucción horaria.","Seleccione al menos una variable."),
    "ru":("Исходное разрешение","С даты","По дату","Измеряемые величины","Загрузить измеренные климатические данные","Границы архива не гарантируют наличие измерений. Коды качества сохраняются опционально.","Исходная статистика и исторические временные метки; без восстановления часовых данных.","Выберите хотя бы одну величину."),
}
_RESOLUTIONS={
    "en":("10 min","Hourly","Daily","Monthly","Annual"),
    "de":("10 min","Stündlich","Täglich","Monatlich","Jährlich"),
    "es":("10 min","Horario","Diario","Mensual","Anual"),
    "ru":("10 мин","Часовые","Суточные","Месячные","Годовые"),
}

@bounded_cache(name="r234d_dwd_collection_catalogues",max_bytes=32*MIB,max_entries=5,
               ttl=18*60*60,singleflight=True)
def cached_bundle(collection):
    return DWDProviderAdapter().bundle(collection)

def browser_catalogue(loader=cached_bundle):
    """Independent collection admission; one failure does not hide others."""
    bundles,errors={},{}
    for collection in COLLECTIONS:
        try:
            rows,archives=loader(collection)
            if rows.empty:
                raise ValueError("Empty DWD collection")
            bundles[collection]=(rows,archives)
        except Exception as exc:
            errors[collection.collection]=str(exc)
    if not bundles:
        return None,None,errors
    frames=[]
    availability={}
    for collection,(rows,_) in bundles.items():
        frames.append(rows)
        for sid in rows.station_id.astype(str):
            availability.setdefault(sid,[]).append(collection.resolution.value)
    combined=pd.concat(frames,ignore_index=True)
    envelope=combined.groupby("station_id").agg(valid_from=("valid_from","min"),valid_to=("valid_to","max"))
    catalog=combined.sort_values("metadata_end").drop_duplicates("station_id",keep="last").copy()
    catalog["available_resolutions"]=catalog.station_id.map(lambda sid:tuple(availability[str(sid)]))
    catalog["valid_from"]=catalog.station_id.map(envelope["valid_from"])
    catalog["valid_to"]=catalog.station_id.map(envelope["valid_to"])
    adapter=DWDProviderAdapter(catalogue_loader=bundles.__getitem__)
    for key in bundles:
        adapter.bundle(key)
    return catalog.reset_index(drop=True),adapter,errors

def _keys(adapter,station_id):
    lookup=getattr(adapter,"_r235a_station_resolutions",None)
    if lookup is not None:
        return tuple(key for key in COLLECTIONS if key in adapter._catalogues and
                     key.resolution.value in lookup.get(station_id,()))
    return tuple(key for key in COLLECTIONS if key in adapter._catalogues
                 and any(s.key.native_id==station_id for s in adapter.stations(key)))

def render_details(st,station_id,station_row):
    render_station_metadata_table(st,station_row,"DEU","Deutscher Wetterdienst (DWD)",station_id=station_id)


def render_station_metadata_table(st,row,country,provider,*,station_id=None,extra=()):
    from .i18n.provider import provider_text
    from .i18n.extended_surface import table_display
    def value(key):
        v=row.get(key)
        return "—" if v is None or pd.isna(v) or str(v).strip()=="" else str(v)
    def numeric(key,fmt,suffix=""):
        v=row.get(key)
        return "—" if v is None or pd.isna(v) else format(float(v),fmt)+suffix
    fields=[
        ("Name",value("name")),("Station ID",str(station_id) if station_id is not None else value("station_id")),
        ("Country",country),("Provider",provider),("Latitude",numeric("latitude",".5f")),
        ("Longitude",numeric("longitude",".5f")),("Elevation",numeric("elevation_m",".0f"," m")),
        ("Valid from",value("valid_from")),("Valid to",value("valid_to")),
    ]+list(extra)
    st.markdown(provider_text(st.session_state,"#### Selected station"))
    from .measured_service import qualification_receipts
    import os
    if qualification_receipts() or os.environ.get("IGE_R232_SEARCH_QUALIFICATION")=="1":
        with st.container(key="_r231_geosphere_station_receipt"):
            st.caption("ID: " + (str(station_id) if station_id is not None else value("station_id")))
    with st.container(key="_r231_geosphere_station_metadata"):
        st.dataframe(table_display(st.session_state,pd.DataFrame(fields,columns=["Field","Value"]),
            label_columns=("Field",)),hide_index=True,use_container_width=True)

def _resolve_dates(key,first,last):
    if last<first:
        raise ValueError("Reversed date selection")
    resolution=key.resolution
    if resolution in FIXED:
        start=pd.Timestamp(first,tz="UTC")
        stop=pd.Timestamp(last,tz="UTC")+pd.Timedelta(days=1)
    else:
        a=kl.period_start(resolution.value,first)
        b=kl.next_period(resolution.value,kl.period_start(resolution.value,last))
        start,stop=pd.Timestamp(a,tz="UTC"),pd.Timestamp(b,tz="UTC")
    return start,stop

def load_dataset(adapter,key,station_id,selected,first,last,*,quality_flags=()):
    """Reuse the bound native request path in the UI and live qualification."""
    start,stop=_resolve_dates(key,first,last)
    station=StationKey(key,station_id)
    from .measured_variable_table import dwd_rows,dwd_retained_columns
    variables={v.native_id:v for v in adapter.variables(station)}
    rows=dwd_rows(key,variables)
    flags=tuple(quality_flags)
    allowed={r.quality for r in rows if r.code in selected and r.quality}
    if len(set(flags))!=len(flags) or not set(flags)<=allowed:
        raise ValueError("Unadmitted DWD quality group selection")
    registry=ProviderRegistry()
    registry.register(adapter)
    registry.admit(key)
    request=ObservationRequest(station=station,variable_ids=tuple(selected),
        start_utc=start.to_pydatetime(),end_utc=stop.to_pydatetime())
    bound=registry.fetch_bound(request)
    dataset=bound.dataset
    if key.resolution in FIXED:
        dataset.data.attrs.update(native_observation_capability_only=True,
            canonical_native_resolution=key.resolution.value,
            canonical_requested_start=start.isoformat(),
            canonical_requested_end_exclusive=stop.isoformat(),
            native_parameter_metadata={field.output_column:{
                "long_name":field.variable.native_id,
                "unit":_canonical_unit(field.output_column),
                "description":field.variable.semantics_reference}
                for field in bound.fields})
    from .observation_coverage import attach
    categories=tuple(dict.fromkeys((*dataset.data.attrs.get("dwd_daily_category_columns",()),
        *(("RSKF",) if key.resolution==Resolution.DAILY and "RSKF" in selected else ()))))
    if categories:dataset.data.attrs["dwd_daily_category_columns"]=categories
    from .dwd_hourly_registry import CATEGORICAL as HOURLY_CATEGORIES
    from .dwd_10min_registry import CATEGORICAL as TEN_CATEGORIES
    hourly=tuple(f.output_column for f in bound.fields if key.resolution==Resolution.HOURLY and f.output_column in HOURLY_CATEGORIES)
    ten=tuple(f.output_column for f in bound.fields if key.resolution==Resolution.TEN_MINUTE and f.output_column in TEN_CATEGORIES)
    if hourly:dataset.data.attrs["dwd_hourly_category_columns"]=hourly
    if ten:dataset.data.attrs["dwd_10min_category_columns"]=ten
    categories=tuple(dict.fromkeys((*categories,*hourly,*ten)))
    attach(dataset.data, ((f.variable.native_id,f.output_column) for f in bound.fields),
           key.resolution.value,start,stop,
           absent_columns=dataset.data.attrs.get("dwd_no_archive_columns",()),native_token_columns=categories)
    # Retain source validation in the adapter; project only the owned UI dataset.
    quality,keep=dwd_retained_columns(dataset.data,key,flags)
    dataset.data.drop(columns=[c for c in quality if c not in keep],inplace=True)
    if key.resolution not in FIXED:
        dataset.data.attrs["dwd_quality_columns"]=keep
    dataset.data.attrs["r235_hf1_quality"]={"requested":flags,"retained":keep,
        "status":"requested_only" if flags else "not_requested",
        "archive_quality_columns":quality}
    notes=tuple(n for n in dataset.provenance.notes if "raw quality levels preserved" not in n and "report-level QN codes retained" not in n)
    notes+=("Original archive contains report-level quality codes; only explicitly selected groups are retained in this dataset.",
            "Missing or unrequested quality flags do not establish verified observation quality.")
    return replace(dataset,provenance=replace(dataset.provenance,notes=notes))

def render_controls(st,adapter,station_id,activate,*,widget_prefix=""):
    state=st.session_state
    locale=get_locale(state)
    labels=_LABELS.get(locale,_LABELS["en"])
    names=dict(zip(COLLECTIONS,_RESOLUTIONS.get(locale,_RESOLUTIONS["en"])))
    keys=_keys(adapter,station_id)
    if not keys:
        st.warning("No DWD collection available.")
        return
    resolution_col,a,b=st.columns(3)
    key=localized_selectbox(resolution_col,state,labels[0],keys,key=widget_prefix+"r234d_"+station_id+"_resolution",
        index=keys.index(COLLECTIONS[1]) if COLLECTIONS[1] in keys else 0,format_func=names.get)
    station=StationKey(key,station_id)
    coverage=adapter.coverage(station)
    spans=[c for c in coverage if c.variable_id is None and c.start_utc is not None]
    low=min(c.start_utc.date() for c in spans)
    high=max((pd.Timestamp(c.end_utc)-pd.Timedelta(seconds=1)).date() for c in spans)
    default_start=max(low,(pd.Timestamp(high)-pd.DateOffset(years=30 if key.resolution==Resolution.ANNUAL else 1)).date())
    prefix=widget_prefix+"r234d_"+station_id+"_"+key.collection
    from .measured_session import date_control
    first=date_control(a,state,labels[1],default_start,min_value=low,max_value=high,key=prefix+"_from")
    last=date_control(b,state,labels[2],high,min_value=low,max_value=high,key=prefix+"_through")
    try:
        start,stop=_resolve_dates(key,first,last)
    except ValueError as exc:
        st.error(str(exc))
        return
    variables={v.native_id:v for v in adapter.variables(station)}
    from .measured_variable_table import render_request_table,dwd_rows
    from .measured_parameter_order import dwd_availability
    rows=dwd_rows(key,variables)
    selected,flags=render_request_table(st,rows,prefix,first,last,archive_quality=True,
        availability=dwd_availability(adapter,station,rows,first,last),
        source_details=(key.collection+" · "+low.isoformat()+" … "+high.isoformat(),labels[5],labels[6]))
    if st.button(labels[4],type="primary",key=prefix+"_load"):
        if not selected:
            st.warning(labels[7])
            return
        try:
            from .measured_memory import load
            load(st,labels[4],"dwd",key.resolution,first,last,selected,flags,
                lambda:load_dataset(adapter,key,station_id,selected,first,last,quality_flags=flags),activate)
            st.rerun()
        except Exception as exc:
            st.error(str(exc))
