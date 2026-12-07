"""R2.35 candidate: one measured browser, native provider contracts.

Only known provider collections are routable. Shared catalogue metadata does
not prove observations. Swiss native-only and DWD native-only policies are
retained; AT fixed-cadence uses its established canonical analysis route.
"""
from datetime import date
import pandas as pd
from .byte_cache import bounded_cache, MIB
from .measured_catalogue import MEASURED_PROVIDERS, MeasuredProvider
from .geosphere_calendar import GeoSphereCalendarAdapter, ALL_COLLECTIONS, CALENDAR_COLLECTIONS
from . import geosphere as geo
from .provider_contract import StationKey, ObservationRequest, ProviderRegistry
from .temporal_contract import Resolution
from .quality_policy import PROVIDER_TO_CANONICAL_ATTR
from .i18n import get_locale
from .i18n.widgets import localized_selectbox, localized_multiselect
from . import meteoswiss_ui as swiss
from . import dwd_universal_ui as dwd
from . import native_calendar_ui as calendar_ui

ORDER=(Resolution.TEN_MINUTE,Resolution.HOURLY,Resolution.DAILY,Resolution.MONTHLY,Resolution.ANNUAL)
AT_KEYS=tuple(sorted(ALL_COLLECTIONS,key=lambda key:ORDER.index(key.resolution)))

def provider_specs():
    return {**MEASURED_PROVIDERS,"dwd":MeasuredProvider("dwd","DWD","DEU","dwd"),**swiss.provider_specs()}

def scope_text(st):
    locale=str(get_locale(st.session_state)).split("-")[0]
    return {
        "en":"Official GeoSphere Austria, DWD and MeteoSwiss station observations. Native resolutions and source identities are preserved.",
        "de":"Offizielle Stationsmessungen von GeoSphere Austria, DWD und MeteoSwiss. Native Auflösung und Quellenidentität bleiben erhalten.",
        "es":"Observaciones oficiales de GeoSphere Austria, DWD y MeteoSwiss. Se conservan las resoluciones nativas y las identidades de origen.",
        "ru":"Официальные наблюдения GeoSphere Austria, DWD и MeteoSwiss. Сохраняются исходные разрешения и идентичность источника."
    }.get(locale,"Official GeoSphere Austria, DWD and MeteoSwiss station observations.")

@bounded_cache(name="r235_at_metadata",max_bytes=32*MIB,max_entries=5,ttl=18*60*60,singleflight=True,scope="session")
def at_metadata(key):
    return GeoSphereCalendarAdapter().metadata(key)

def at_catalogue(loader=at_metadata):
    frames=[];metadata={};errors={};by_id={}
    for key in AT_KEYS:
        try:
            meta=loader(key)
            rows=geo.station_catalog(meta)
            if rows.empty or rows.station_id.duplicated().any():
                raise ValueError("Empty or ambiguous GeoSphere resource metadata")
            metadata[key]=meta
            frames.append(rows.assign(_r235_resolution=key.resolution.value))
            for sid in rows.station_id.astype(str):
                by_id.setdefault(sid,[]).append(key.resolution.value)
        except Exception as exc:
            errors[key.collection]=str(exc)
    if not frames:return None,None,errors
    # Prefer hourly location metadata when present, preserving each resource's
    # original station object for actual requests. No cross-resource data merge.
    combined=pd.concat(frames,ignore_index=True)
    combined["_priority"]=combined["_r235_resolution"].map(lambda r:0 if r=="hourly" else 1)
    rows=combined.sort_values("_priority",kind="stable").drop_duplicates("station_id").copy()
    rows["available_resolutions"]=rows.station_id.astype(str).map(lambda sid:tuple(by_id[sid]))
    rows=rows.drop(columns=["_priority","_r235_resolution"]).reset_index(drop=True)
    def supplied(*,resource_id,timeout_s):
        key=next((k for k in metadata if k.collection==resource_id),None)
        if key is None:raise ValueError("GeoSphere resource not admitted")
        return metadata[key]
    adapter=GeoSphereCalendarAdapter(metadata_loader=supplied,calendar_metadata_loader=supplied)
    for key in metadata:adapter.metadata(key)
    return rows,adapter,errors

def browser_catalogues(at_loader=at_catalogue,de_loader=dwd.browser_catalogue,swiss_loader=swiss.browser_catalogues):
    catalogues={};errors={}
    at_adapter=de_adapter=None
    try:
        rows,at_adapter,err=at_loader()
        if rows is not None and not rows.empty:catalogues["geosphere"]=rows
        errors.update({"GeoSphere "+k:v for k,v in err.items()})
    except Exception as exc:errors["GeoSphere"]=str(exc)
    try:
        rows,de_adapter,err=de_loader()
        if rows is not None and not rows.empty:catalogues["dwd"]=rows
        errors.update({"DWD "+k:v for k,v in err.items()})
    except Exception as exc:errors["DWD"]=str(exc)
    try:
        rows,bundles,err=swiss_loader()
        catalogues.update(rows)
        errors.update({"MeteoSwiss "+k:v for k,v in err.items()})
    except Exception as exc:
        bundles={};errors["MeteoSwiss"]=str(exc)
    return catalogues,provider_specs(),at_adapter,de_adapter,bundles,errors

def at_keys(adapter,station_id):
    lookup=getattr(adapter,"_r235a_station_resolutions",None)
    if lookup is not None:
        return tuple(key for key in AT_KEYS if key in adapter._metadata and
                     key.resolution.value in lookup.get(station_id,()))
    return tuple(key for key in AT_KEYS if key in adapter._metadata and
                 any(s.key.native_id==station_id for s in adapter.stations(key)))

def resolve_dates(key,first,last):
    if last<first:raise ValueError("Reversed date selection")
    start=pd.Timestamp(first,tz="UTC")
    stop=pd.Timestamp(last,tz="UTC")+pd.Timedelta(days=1)
    if key.resolution==Resolution.MONTHLY:
        start=start.replace(day=1)
        stop=pd.Timestamp(last,tz="UTC").replace(day=1)+pd.offsets.MonthBegin(1)
    elif key.resolution==Resolution.ANNUAL:
        start=start.replace(month=1,day=1)
        stop=pd.Timestamp(last,tz="UTC").replace(month=1,day=1)+pd.offsets.YearBegin(1)
    return start,stop

def at_variables(adapter,station,coverage_rows=None):
    # Resource-supported is not a claim of per-station numeric availability.
    coverage={c.variable_id for c in (adapter.coverage(station) if coverage_rows is None else coverage_rows) if c.variable_id is not None}
    return {v.native_id:v for v in adapter.variables(station) if v.native_id in coverage}

def load_at(adapter,key,station_id,selected,first,last,*,quality_flags=()):
    station=StationKey(key,station_id)
    selected=tuple(selected)
    if key not in at_keys(adapter,station_id) or not selected or len(set(selected))!=len(selected):
        raise ValueError("Invalid GeoSphere collection, station or selection")
    variables=at_variables(adapter,station)
    if not set(selected)<=set(variables):
        raise ValueError("Unadmitted GeoSphere variable")
    params=geo.parse_parameters(adapter.metadata(key))
    allowed={code+"_flag" for code in selected if code+"_flag" in params and
                params[code+"_flag"].unit.strip().lower()=="code"}
    flags=tuple(quality_flags)
    if len(set(flags))!=len(flags) or not set(flags)<=allowed:
        raise ValueError("Unadmitted GeoSphere quality flag selection")
    start,stop=resolve_dates(key,first,last)
    request=ObservationRequest(station=station,variable_ids=selected,start_utc=start.to_pydatetime(),
        end_utc=stop.to_pydatetime(),quality_flag_ids=flags)
    registry=ProviderRegistry()
    registry.register(adapter);registry.admit(key)
    bound=registry.fetch_bound(request)
    ds=bound.dataset
    ds.data.attrs["r235_hf1_quality"]={"requested":flags,
        "retained":tuple(f.quality_column for f in bound.fields if f.quality_column is not None),
        "status":"requested_only" if flags else "not_requested"}
    ds.data.attrs["r235_provider_binding"]={
        "provider":key.provider,"collection":key.collection,"resolution":key.resolution.value,
        "station_id":station_id,"request_start_utc":start.isoformat(),"request_end_exclusive_utc":stop.isoformat(),
        "reference_label_origin":bound.reference_label_origin,"measurement_bounds_known":bound.measurement_bounds_known,
        "fields":tuple({"native_id":f.variable.native_id,"output_column":f.output_column,
            "quality_column":f.quality_column} for f in bound.fields)}
    if key.resolution in (Resolution.TEN_MINUTE,Resolution.HOURLY):
        ds.data.attrs[PROVIDER_TO_CANONICAL_ATTR]={f.variable.native_id:f.output_column for f in bound.fields}
        from .geosphere_extra_fields import EXTRA,NUMERIC_UNITS
        extra=EXTRA.get(key.collection,{})
        if any(c in extra for c in selected):
            from .climate_model import CANONICAL_VARIABLES
            ds.data.attrs["r242a_extended_fixed"]=True
            ds.data.attrs["canonical_native_resolution"]=key.resolution.value
            ds.data.attrs["canonical_requested_start"]=start.isoformat()
            ds.data.attrs["canonical_requested_end_exclusive"]=stop.isoformat()
            ds.data.attrs["native_parameter_metadata"]={
                f.output_column:{"long_name":params[f.variable.native_id].long_name,
                    "description":params[f.variable.native_id].description,
                    "unit":NUMERIC_UNITS.get(f.output_column,
                        CANONICAL_VARIABLES[f.output_column].unit if f.output_column in CANONICAL_VARIABLES else params[f.variable.native_id].unit),
                    "native_id":f.variable.native_id}
                for f in bound.fields}
    from .observation_coverage import attach
    from .geosphere_extra_fields import native_token_fields
    tokens=set(native_token_fields(params,selected))
    token_columns=tuple(f.output_column for f in bound.fields if f.variable.native_id in tokens)
    if token_columns:ds.data.attrs["r242a_native_token_columns"]=token_columns
    attach(ds.data, ((f.variable.native_id,f.output_column) for f in bound.fields),
           key.resolution.value,start,stop,native_token_columns=token_columns)
    return ds

def render_at_details(st,row):
    st.markdown("#### "+str(row["name"]))
    with st.container(key="_r231_geosphere_station_receipt"):
        st.caption("ID: "+str(row.station_id))
    st.caption("AUT · GeoSphere Austria")
    st.caption(f"{row.latitude:.5f}, {row.longitude:.5f}")
    st.caption(", ".join(calendar_ui.label(st.session_state,r) for r in row.available_resolutions))

def render_at_controls(st,adapter,row,activate,*,widget_prefix=""):
    state=st.session_state;sid=str(row.station_id);keys=at_keys(adapter,sid)
    label,_=swiss.labels(st)
    if not keys:st.warning(label[13]);return
    key=localized_selectbox(st,state,label[0],keys,key=widget_prefix+"r235_at_"+sid+"_resolution",
        index=next((i for i,k in enumerate(keys) if k.resolution==Resolution.HOURLY),0),
        format_func=lambda k:calendar_ui.label(state,k.resolution.value))
    with st.container(key=widget_prefix+"_r235_at_resource"):
        st.caption(key.collection)
    station=StationKey(key,sid);actual=adapter._station(station)
    metadata=adapter.metadata(key)
    # Station-year is an explicit, strict hourly EPW audit, not a calendar
    # aggregate or part of the ordinary optional-QC variable request. Keep
    # its existing report/session contract on the main measured route only.
    if not widget_prefix and key.resolution==Resolution.HOURLY:
        from .station_year_ui import render_station_year
        render_station_year(st,actual,metadata)
    params=geo.parse_parameters(metadata);coverage_rows=adapter.coverage(station)
    variables=at_variables(adapter,station,coverage_rows)
    if not variables:st.warning(label[13]);return
    today=pd.Timestamp.now(tz="UTC").date()
    if key in CALENDAR_COLLECTIONS:
        low,high,default_start,default_end=calendar_ui._default_dates(CALENDAR_COLLECTIONS[key],actual)
    else:
        # Metadata validity is a request default, not a guarantee of observations.
        parsed=pd.to_datetime(actual.valid_from,errors="coerce")
        ended=pd.to_datetime(actual.valid_to,errors="coerce")
        low=parsed.date() if pd.notna(parsed) else date(1900,1,1)
        high=min(today,ended.date()) if pd.notna(ended) else today
        if high<low:st.warning(label[13]);return
        default_end=high
        default_start=max(low,(pd.Timestamp(high)-pd.DateOffset(years=1)).date())
    prefix=widget_prefix+"r235_at_"+sid+"_"+key.collection
    st.caption(label[6]);st.caption(label[12])
    from .measured_session import date_control,request_receipt
    a,b=st.columns(2)
    first=date_control(a,state,label[1],default_start,min_value=low,max_value=high,key=prefix+"_from")
    last=date_control(b,state,label[2],default_end,min_value=low,max_value=high,key=prefix+"_through")
    from .measured_variable_table import render,at_rows
    from .measured_parameter_order import at_availability
    rows=at_rows(key,variables,params)
    selected,flags=render(st,rows,prefix,availability=at_availability(rows,coverage_rows))
    request_receipt(st,prefix,first,last,selected)
    if st.button(label[4],type="primary",key=prefix+"_load"):
        if not selected:st.warning(label[7]);return
        try:
            from .measured_memory import load
            load(st,label[4],"geosphere",key.resolution,first,last,selected,flags,
                lambda:load_at(adapter,key,sid,selected,first,last,quality_flags=flags),activate)
            st.rerun()
        except Exception as exc:st.error(str(exc))
