"""Native daily and annual GeoSphere collections, shared calendar transport.

No resampling, no inferred physical observation windows, no public admission.
Calendar labels select provider-published statistics, not measurement intervals.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from types import MappingProxyType
from urllib.parse import urlencode
import time

import numpy as np
import pandas as pd

from . import geosphere as geo
from .climate_model import (ClimateLocation, ClimateProvenance,
                            ClimateTemporalMetadata, build_canonical_dataset)
from .dataset_binding import BoundClimateDataset, FieldBinding
from .provider_contract import CollectionKey, Evidence, Coverage, Variable, Statistic
from .temporal_contract import Resolution, ReferenceRole
from .geosphere_provider import GeoSphereAdapter, COLLECTIONS


@dataclass(frozen=True)
class CalendarCollection:
    key: CollectionKey
    doi: str
    nominal_minutes: int  # compatibility only, NEVER a physical period length
    documented_start: str

    @property
    def endpoint(self):
        return f"{geo.GEOSPHERE_API_BASE}/station/historical/{self.key.collection}"

    @property
    def dataset_page(self):
        return f"https://data.hub.geosphere.at/en/dataset/{self.key.collection}"


DAILY = CalendarCollection(CollectionKey("geosphere","klima-v2-1d",Resolution.DAILY),
                           "https://doi.org/10.60669/gs6w-jd70",1440,"1775-01-01")
ANNUAL = CalendarCollection(CollectionKey("geosphere","klima-v2-1y",Resolution.ANNUAL),
                            "https://doi.org/10.60669/6yna-mw14",525600,"1768-01-01")
CALENDAR_COLLECTIONS = MappingProxyType({spec.key:spec for spec in (DAILY,ANNUAL)})
ALL_COLLECTIONS = (*COLLECTIONS, DAILY.key, ANNUAL.key)
RAW_LABEL_ATTR = "geosphere_raw_reference_label_column"
RAW_LABEL_COLUMN = "_provider_reference_timestamp"


def _request_bounds(request):
    spec = CALENDAR_COLLECTIONS[request.station.collection]
    start, stop = pd.Timestamp(request.start_utc), pd.Timestamp(request.end_utc)
    for stamp in (start,stop):
        if stamp != stamp.normalize():
            raise ValueError("Select complete UTC calendar labels")
        if spec.key.resolution == Resolution.ANNUAL and (stamp.month,stamp.day)!=(1,1):
            raise ValueError("Annual requests require complete calendar years")
    if stop <= start:
        raise ValueError("Empty calendar request")
    return spec,start,stop


def _count(spec,start,stop):
    if spec.key.resolution == Resolution.ANNUAL:
        return stop.year-start.year
    return (stop-start).days


def _advance(spec,start,periods):
    if spec.key.resolution == Resolution.ANNUAL:
        return start+pd.DateOffset(years=periods)
    return start+pd.Timedelta(days=periods)


def _query(spec,station_id,parameters,start,stop):
    return {"station_ids":station_id,"parameters":",".join(parameters),
            "start":start.strftime("%Y-%m-%dT%H:%M"),
            "end":(stop-pd.Timedelta(minutes=1)).strftime("%Y-%m-%dT%H:%M")}


def calendar_batches(request,parameters,*,max_datapoints=geo.DEFAULT_BATCH_DATAPOINTS):
    spec,start,stop=_request_bounds(request)
    parameters=tuple(parameters)
    if not parameters or len(set(parameters))!=len(parameters):
        raise ValueError("Explicit unique parameters required")
    if type(max_datapoints) is not int or not 0<max_datapoints<=geo.MAX_REQUEST_DATAPOINTS:
        raise ValueError("Invalid batch limit")
    per_batch=max_datapoints//len(parameters)
    if per_batch<1:
        raise ValueError("Batch cannot fit one native calendar record")
    while start<stop:
        end=_advance(spec,start,min(per_batch,_count(spec,start,stop)))
        yield start,end,_query(spec,request.station.native_id,parameters,start,end)
        start=end


def _read_batch(spec,request,parameters,start,stop,*,timeout_s,depth=0,native_tokens=()):
    query=_query(spec,request.station.native_id,parameters,start,stop)
    last_error=None
    payload=None
    for attempt in range(geo.MAX_TRANSIENT_ATTEMPTS):
        try:
            payload=geo._bounded_get_json(spec.endpoint,params=query,timeout_s=timeout_s)
            break
        except Exception as exc:
            last_error=exc
            if geo._is_response_size_error(exc):
                break
            if not geo._is_transient_provider_error(exc):
                raise
            if attempt+1<geo.MAX_TRANSIENT_ATTEMPTS:
                time.sleep(geo.RETRY_BACKOFF_BASE_SECONDS*2**attempt)
    if payload is None:
        n=_count(spec,start,stop)
        if n<2 or depth>=geo.MAX_ADAPTIVE_SPLIT_DEPTH:
            raise RuntimeError("Calendar request failed within bounded retry/split policy") from last_error
        split=_advance(spec,start,n//2)
        return (_read_batch(spec,request,parameters,start,split,timeout_s=timeout_s,depth=depth+1,native_tokens=native_tokens)
                +_read_batch(spec,request,parameters,split,stop,timeout_s=timeout_s,depth=depth+1,native_tokens=native_tokens))
    frame=geo.parse_station_data_response(payload,request.station.native_id,parameters,
                                         strict_identity=True,
                                         **({"native_token_fields":native_tokens} if native_tokens else {}))
    # The legacy parser converts nonnumeric tokens to NaN. Do not silently
    # lose source observations (e.g. clock strings or categorical labels).
    native_entries=payload["features"][0]["properties"]["parameters"]
    for field in parameters:
        entry=native_entries.get(field)
        raw=entry.get("data") if isinstance(entry,dict) else None
        if isinstance(raw,list):
            for value in raw:
                if value is not None and not isinstance(value,(int,float,bool)) and not (field in native_tokens and isinstance(value,str)):
                    raise ValueError(f"Native parameter {field} contains nonnumeric source tokens; "
                                     "typed categorical preservation is not qualified")
    labels=payload["timestamps"]
    if any(not isinstance(label,str) for label in labels):
        raise ValueError("Unexpected provider reference label format")
    frame[RAW_LABEL_COLUMN]=labels
    idx=frame.index
    if not ((idx>=start)&(idx<stop)).all():
        raise ValueError("Provider labels outside requested calendar batch")
    bins=idx.year if spec.key.resolution==Resolution.ANNUAL else idx.normalize()
    if pd.Index(bins).has_duplicates:
        raise ValueError("Multiple reference labels in one native calendar period")
    return [(frame,f"{spec.endpoint}?{urlencode(query)}")]


class GeoSphereCalendarAdapter(GeoSphereAdapter):
    """One provider registry entry for all five native resources.

    Daily/annual extend the existing adapter; fixed cadence and monthly continue
    to use the exact B-Q implementation. No new global resource registration.
    """

    def __init__(self,*,calendar_metadata_loader=None,**kwargs):
        super().__init__(**kwargs)
        self._calendar_metadata_loader=calendar_metadata_loader

    def collections(self):
        return ALL_COLLECTIONS

    def metadata(self,collection):
        if collection not in CALENDAR_COLLECTIONS:
            return super().metadata(collection)
        if collection not in self._metadata:
            spec=CALENDAR_COLLECTIONS[collection]
            if self._calendar_metadata_loader is None:
                meta=geo._bounded_get_json(spec.endpoint+"/metadata",timeout_s=self._timeout_s)
            else:
                meta=self._calendar_metadata_loader(resource_id=collection.collection,timeout_s=self._timeout_s)
            # Validate the official response schema, not a fabricated catalogue.
            geo.parse_stations(meta)
            geo.parse_parameters(meta)
            self._metadata[collection]=meta
        return self._metadata[collection]

    def variables(self,station):
        if station.collection not in CALENDAR_COLLECTIONS:
            return super().variables(station)
        self._station(station)
        spec=CALENDAR_COLLECTIONS[station.collection]
        parameters=geo.parse_parameters(self.metadata(station.collection))
        # The provider publishes many distinct daily/yearly statistics. Keep
        # exact native identity and unit; don't infer an aggregation or alias
        # from a name fragment or from the monthly field mapping.
        return tuple(Variable(name,p.unit or "unknown",Statistic.PROVIDER_DEFINED,
                              ReferenceRole.PROVIDER_REFERENCE,None,spec.dataset_page)
                     for name,p in parameters.items() if not name.endswith("_flag"))

    def coverage(self,station):
        if station.collection not in CALENDAR_COLLECTIONS:
            return super().coverage(station)
        self._station(station)
        source=CALENDAR_COLLECTIONS[station.collection].endpoint+"/metadata"
        return (Coverage(station,None,None,None,Evidence.STATION,source),
                *(Coverage(station,v.native_id,None,None,Evidence.RESOURCE,source)
                  for v in self.variables(station)))

    def _calendar_query(self,request):
        variables={v.native_id:v for v in self.variables(request.station)}
        if not set(request.variable_ids).issubset(variables):
            raise ValueError("Unknown native calendar parameter")
        if RAW_LABEL_COLUMN in request.variable_ids:
            raise ValueError("Reserved native output column collision")
        parameters=geo.parse_parameters(self.metadata(request.station.collection))
        for flag in request.quality_flag_ids:
            if (not flag.endswith("_flag") or flag.removesuffix("_flag") not in request.variable_ids
                    or flag not in parameters or parameters[flag].unit.strip().lower()!="code"):
                raise ValueError("Unknown or unmatched quality flag")
        return variables,request.variable_ids+request.quality_flag_ids

    def estimate_records(self,request):
        if request.station.collection not in CALENDAR_COLLECTIONS:
            return super().estimate_records(request)
        spec,start,stop=_request_bounds(request)
        self._calendar_query(request)
        return _count(spec,start,stop)

    def estimate_datapoints(self,request):
        if request.station.collection not in CALENDAR_COLLECTIONS:
            return super().estimate_datapoints(request)
        _,parameters=self._calendar_query(request)
        return self.estimate_records(request)*len(parameters)

    def fetch_bound(self,request):
        if request.station.collection not in CALENDAR_COLLECTIONS:
            return super().fetch_bound(request)
        spec,start,stop=_request_bounds(request)
        station=self._station(request.station)
        meta=self.metadata(request.station.collection)
        variables,parameters=self._calendar_query(request)
        from .geosphere_extra_fields import native_token_fields
        native_tokens=native_token_fields(geo.parse_parameters(meta),request.variable_ids)
        plans=list(calendar_batches(request,parameters))
        from .measured_memory import checkpoint
        batches=[]
        for i,(a,b,query) in enumerate(plans,1):
            checkpoint("GeoSphere calendar next batch")
            geo._emit_progress(self._progress_callback,event="batch_start",
                completed_batches=i-1,total_batches=len(plans),batch_number=i,query=query)
            batches.extend(_read_batch(spec,request,parameters,a,b,timeout_s=self._timeout_s,native_tokens=native_tokens))
            geo._emit_progress(self._progress_callback,event="batch_complete",
                completed_batches=i,total_batches=len(plans),batch_number=i,query=query)
        frame=pd.concat([f for f,_ in batches]).sort_index(kind="mergesort")
        if frame.empty or frame.index.has_duplicates:
            raise ValueError("Empty or duplicate calendar observations")
        bins=frame.index.year if spec.key.resolution==Resolution.ANNUAL else frame.index.normalize()
        if pd.Index(bins).has_duplicates:
            raise ValueError("Duplicate calendar period across batches")
        selected=list(request.variable_ids)
        numeric=[c for c in selected if c not in native_tokens]
        if not (np.isfinite(frame[numeric].apply(pd.to_numeric,errors="coerce").to_numpy(dtype=float,na_value=np.nan)).any()
                or frame[list(native_tokens)].notna().to_numpy().any()):
            raise ValueError("No finite native climate observations")
        # No missing-period fabrication, no edge trimming, no unit conversion.
        # Preserve provider codes and the original source timestamp string.
        flag_map={flag:geo.quality_flag_column(flag.removesuffix("_flag")) for flag in request.quality_flag_ids}
        if set(flag_map.values()) & set(selected) or RAW_LABEL_COLUMN in selected:
            raise ValueError("Reserved native output column collision")
        frame=frame.rename(columns=flag_map)
        parsed=geo.parse_parameters(meta)
        frame.attrs.update({
            "geosphere_resource_id":spec.key.collection,
            "canonical_native_resolution":spec.key.resolution.value,
            "canonical_analysis_resolution":spec.key.resolution.value,
            "canonical_frame_role":f"native-{spec.key.resolution.value}",
            "canonical_requested_start":start.isoformat(),
            "canonical_requested_end_exclusive":stop.isoformat(),
            RAW_LABEL_ATTR:RAW_LABEL_COLUMN,
            "geosphere_parameter_metadata":{
                v:{"long_name":parsed[v].long_name,"unit":parsed[v].unit,
                   "description":parsed[v].description,"code_list_ref":parsed[v].code_list_ref}
                for v in selected},
            geo.QUALITY_CODEBOOK_ATTR:{v:geo.quality_flag_codebook(meta,v) for v in selected},
            "native_calendar_capability_only":True,
        })
        dataset=build_canonical_dataset(
            climate_id=f"geosphere:{spec.key.collection}:{station.station_id}",
            display_name=f"{station.name} — GeoSphere {spec.key.resolution.value}",
            data=frame,
            location=ClimateLocation(station.latitude,station.longitude,station.elevation_m,
                                     station.name,station.state,"Austria",station.station_id),
            temporal=ClimateTemporalMetadata(spec.nominal_minutes,"historical","UTC","unknown",
                         tuple(sorted(set(int(y) for y in frame.index.year)))),
            provenance=ClimateProvenance(
                provider="GeoSphere Austria",dataset=spec.key.collection,
                source_format="Dataset API JSON",source_name=f"GeoSphere station {station.station_id}",
                source_reference="\n".join(ref for _,ref in batches),provider_station_id=station.station_id,
                retrieval_time_utc=datetime.now(timezone.utc).isoformat(),
                notes=("CC BY 4.0",f"Dataset DOI: {spec.doi}",
                       "Native provider statistics, not synthesized hourly data.",
                       "Calendar reference labels do not establish measurement windows.")))
        fields=tuple(FieldBinding(variables[v],v,flag_map.get(v+"_flag")) for v in selected)
        geo._emit_progress(self._progress_callback,event="load_complete",
            completed_batches=len(plans),total_batches=len(plans),batch_number=len(plans),query=plans[-1][2])
        return BoundClimateDataset(dataset,request,fields)
