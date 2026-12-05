"""Candidate universal GeoSphere binding, retaining the existing numerical path.

No Streamlit state or runtime UI patches are installed by this module.
Legacy resource registration is explicit on adapter construction, until the
existing resource registry itself is consolidated.
"""
from __future__ import annotations

from datetime import datetime
from typing import Callable, Mapping
import pandas as pd

from . import geosphere as geo
from . import geosphere_monthly as monthly
from .climate_model import CANONICAL_VARIABLES
from .dataset_binding import BoundClimateDataset, FieldBinding
from .geosphere_query_parameters import strict_provider_parameters_with_quality_flags
from .geosphere_resource_overlay import apply_geosphere_resource_overlay
from .provider_contract import (CollectionKey, StationKey, Station, Variable, Coverage,
                                Evidence, Statistic, ObservationRequest)
from .source_parity_longterm_hotfix import trim_empty_measured_edges
from .temporal_contract import Resolution, ReferenceRole


COLLECTIONS = (
    CollectionKey("geosphere", "klima-v2-10min", Resolution.TEN_MINUTE),
    CollectionKey("geosphere", "klima-v2-1h", Resolution.HOURLY),
    CollectionKey("geosphere", monthly.MONTHLY_RESOURCE_ID, Resolution.MONTHLY),
)


def _legacy_range(request: ObservationRequest) -> tuple[pd.Timestamp, pd.Timestamp]:
    """Convert aligned half-open UTC requests to legacy inclusive minute API.

    For monthly requests the UI selects complete calendar labels, not arbitrary
    partial months. Retain the old calendar-month batching algorithm.
    """
    start = pd.Timestamp(request.start_utc)
    stop = pd.Timestamp(request.end_utc)
    if start != start.floor("min") or stop != stop.floor("min"):
        raise ValueError("GeoSphere legacy request resolution is whole minutes")
    r = request.station.collection.resolution
    if r == Resolution.MONTHLY:
        for t in (start, stop):
            if t.day != 1 or t != t.normalize():
                raise ValueError("Monthly request must select complete UTC calendar labels")
    else:
        minutes = 10 if r == Resolution.TEN_MINUTE else 60
        if start.minute % minutes or stop.minute % minutes:
            raise ValueError("Request boundaries must align with native resolution")
    return start, stop - pd.Timedelta(minutes=1)


class GeoSphereAdapter:
    provider_id = "geosphere"

    def __init__(self, *, metadata_loader: Callable | None = None,
                 timeout_s: int = geo.DEFAULT_TIMEOUT_SECONDS, progress_callback=None,
                 legacy_request_range: tuple[pd.Timestamp, pd.Timestamp] | None = None,
                 committed_query_parameters: tuple[str, ...] | None = None):
        # Reuse the two existing declarative resource registration functions,
        # not the Streamlit wrapper chain. No production admission occurs here.
        apply_geosphere_resource_overlay()
        monthly.ensure_monthly_resource_registered()
        self._metadata_loader = metadata_loader or geo.fetch_metadata
        self._timeout_s = timeout_s
        self._progress_callback = progress_callback
        self._legacy_request_range = legacy_request_range
        self._committed_query_parameters = committed_query_parameters
        self._metadata: dict[CollectionKey, Mapping] = {}

    def collections(self):
        return COLLECTIONS

    def metadata(self, collection: CollectionKey):
        if collection not in COLLECTIONS:
            raise KeyError("Unsupported GeoSphere collection")
        if collection not in self._metadata:
            self._metadata[collection] = self._metadata_loader(
                resource_id=collection.collection, timeout_s=self._timeout_s)
        return self._metadata[collection]

    def _station(self, key: StationKey):
        matches = [s for s in geo.parse_stations(self.metadata(key.collection))
                   if s.station_id == key.native_id]
        if len(matches) != 1:
            raise ValueError("GeoSphere station is not uniquely identified")
        return matches[0]

    def stations(self, collection):
        return tuple(Station(StationKey(collection,s.station_id),s.name,s.latitude,s.longitude)
                     for s in geo.parse_stations(self.metadata(collection)))

    def _mapping(self, key):
        meta = self.metadata(key.collection)
        if key.collection.resolution == Resolution.MONTHLY:
            return monthly.monthly_parameter_mapping(meta)
        return geo.supported_parameter_mapping(meta, resource_id=key.collection.collection)

    def variables(self, station):
        self._station(station)
        meta = self.metadata(station.collection)
        parameters = geo.parse_parameters(meta)
        result = []
        is_monthly = station.collection.resolution == Resolution.MONTHLY
        for native_id, spec in self._mapping(station).items():
            # Preserve native monthly provider statistics. Do not silently
            # generalize existing monthly analysis aliases into new claims.
            # For fixed cadence, canonical identity denotes legacy mapping,
            # while unknown state/mean semantics remain provider-defined.
            statistic = Statistic.PROVIDER_DEFINED
            meaning = spec.interval_semantics.lower()
            if not is_monthly:
                statistic = {"minimum": Statistic.MIN, "maximum": Statistic.MAX,
                             "sum": Statistic.SUM, "duration": Statistic.DURATION,
                             "paired with maximum gust": Statistic.PAIRED_MAX_DIRECTION,
                             "mean irradiance converted to interval irradiation": Statistic.MEAN}.get(
                                 meaning, Statistic.PROVIDER_DEFINED)
            result.append(Variable(native_id, parameters[native_id].unit or "unknown",
                                   statistic, ReferenceRole.PROVIDER_REFERENCE,
                                   None if is_monthly or native_id=="zeitx" else spec.canonical_name,
                                   geo.resource_spec(station.collection.collection).dataset_page))
        return tuple(result)

    def coverage(self, station):
        self._station(station)
        meta = self.metadata(station.collection)
        resource = station.collection.collection
        source = geo.resource_spec(resource).metadata_endpoint
        mapping = self._mapping(station)
        rows = [Coverage(station,None,None,None,Evidence.STATION,source)]
        statuses = {} if station.collection.resolution == Resolution.MONTHLY else (
            geo.station_parameter_capability_index(meta,resource_id=resource).get(station.native_id,{}))
        for native in mapping:
            status = statuses.get(native)
            if status == geo.CAPABILITY_STATION_UNAVAILABLE:
                continue
            evidence = Evidence.STATION if status == geo.CAPABILITY_STATION_CONFIRMED else Evidence.RESOURCE
            rows.append(Coverage(station,native,None,None,evidence,source))
        # Raw validity dates remain accessible through metadata(); they are not
        # converted into unverified per-variable half-open coverage intervals.
        return tuple(rows)

    def _query(self, request):
        meta = self.metadata(request.station.collection)
        mapping = self._mapping(request.station)
        if not set(request.variable_ids).issubset(mapping):
            raise ValueError("Unknown selected native variable")
        resource = request.station.collection.collection
        is_monthly = request.station.collection.resolution == Resolution.MONTHLY
        if is_monthly:
            query = monthly.selected_monthly_query_parameters(
                meta, request.variable_ids, selected_flag_names=request.quality_flag_ids)
        else:
            complete = strict_provider_parameters_with_quality_flags(
                meta, request.variable_ids, resource_id=resource)
            # Independent requests use the established strict validator's
            # ordered sequence, retaining only explicitly requested flags.
            selected = set(request.variable_ids) | set(request.quality_flag_ids)
            query = tuple(name for name in complete if name in selected)
            outputs = [mapping[v].canonical_name for v in request.variable_ids]
            if len(set(outputs)) != len(outputs):
                raise ValueError("Selected native variables map to the same legacy canonical field")
        if not set(request.quality_flag_ids).issubset(set(query) - set(request.variable_ids)):
            raise ValueError("Unknown or unmatched selected quality flag")
        committed = self._committed_query_parameters
        if committed is not None:
            # The mature UI selector may append quality flags instead of
            # interleaving them. Keep its exact query order, never infer or
            # admit additional fields, duplicates, or changed physical order.
            if (not isinstance(committed, tuple)
                    or len(committed) != len(query)
                    or set(committed) != set(query)
                    or tuple(name for name in committed if name in request.variable_ids) != request.variable_ids):
                raise ValueError("Committed provider query does not match the validated selection")
            if is_monthly and committed != query:
                # The native monthly loader owns its established ordering.
                raise ValueError("Committed monthly query differs from the native loader")
            query = committed
        return meta, mapping, query

    def _request_range(self, request):
        start, end = _legacy_range(request)
        if self._legacy_request_range is None:
            return start, end
        original_start, original_end = map(pd.Timestamp, self._legacy_request_range)
        if any(t.tz is None or t != t.floor("min") for t in (original_start, original_end)):
            raise ValueError("Legacy bounds require explicit whole-minute timestamps")
        original_start, original_end = original_start.tz_convert("UTC"), original_end.tz_convert("UTC")
        if original_start > original_end:
            raise ValueError("Invalid legacy date range")
        resolution = request.station.collection.resolution
        if resolution == Resolution.MONTHLY:
            first = original_start.normalize().replace(day=1)
            last_exclusive = original_end.normalize().replace(day=1) + pd.DateOffset(months=1)
        else:
            minutes = 10 if resolution == Resolution.TEN_MINUTE else 60
            first = original_start
            last_exclusive = original_end.floor(f"{minutes}min") + pd.Timedelta(minutes=minutes)
        if first != start or last_exclusive != pd.Timestamp(request.end_utc):
            raise ValueError("Legacy dates do not match selected native labels")
        # Preserve the exact existing UI/API boundaries; the sidecar separately
        # records the set of selected native labels, not physical bounds.
        return original_start, original_end

    def estimate_records(self, request):
        start,end = self._request_range(request)
        self._query(request)
        if request.station.collection.resolution == Resolution.MONTHLY:
            return monthly.estimate_monthly_datapoints(start,end,1)
        return geo.estimate_request_datapoints(start,end,1,resource_id=request.station.collection.collection)

    def estimate_datapoints(self, request):
        _,_,query = self._query(request)
        return self.estimate_records(request) * len(query)

    def fetch_bound(self, request):
        station = self._station(request.station)
        start,end = self._request_range(request)
        meta,mapping,query = self._query(request)
        resource = request.station.collection.collection
        is_monthly = request.station.collection.resolution == Resolution.MONTHLY
        if is_monthly:
            dataset = monthly.fetch_monthly_dataset(
                station=station,start=start,end=end,metadata=meta,
                provider_parameters=request.variable_ids,selected_flag_names=request.quality_flag_ids,
                timeout_s=self._timeout_s,progress_callback=self._progress_callback,strict_identity=True)
        else:
            # Same bounded transport, conversion builder and edge trimming as
            # the legacy path; explicit flag selection replaces session wrapper.
            frame,references = geo.fetch_station_provider_frame(
                station_id=station.station_id,start=start,end=end,provider_parameters=query,
                resource_id=resource,timeout_s=self._timeout_s,progress_callback=self._progress_callback,strict_identity=True)
            dataset = geo.build_canonical_station_dataset(
                station=station,provider_frame=frame,
                mapping={native:mapping[native] for native in request.variable_ids},
                resource_id=resource,metadata=meta,request_reference="\n".join(references),
                request_count=len(references))
            dataset.data.attrs["canonical_requested_start"] = start.isoformat()
            dataset.data.attrs["canonical_requested_end"] = end.isoformat()
            from .geosphere_extra_fields import EXTRA
            if set(request.variable_ids).intersection(EXTRA.get(resource,{})):
                # Retain all selected native fields, even if none is an
                # EPW canonical physical input. Flags do not admit a request.
                dataset=trim_empty_measured_edges(dataset,columns=tuple(mapping[v].canonical_name for v in request.variable_ids))
            else:
                dataset = trim_empty_measured_edges(dataset)
        if dataset.data.attrs.get("geosphere_resource_id") != resource:
            raise ValueError("Returned GeoSphere resource mismatch")
        if dataset.climate_id != f"geosphere:{resource}:{station.station_id}":
            raise ValueError("Returned GeoSphere climate identity mismatch")
        variables = {v.native_id:v for v in self.variables(request.station)}
        fields = tuple(FieldBinding(
            variables[native],native if is_monthly else mapping[native].canonical_name,
            geo.quality_flag_column(native) if f"{native}_flag" in request.quality_flag_ids else None)
            for native in request.variable_ids)
        return BoundClimateDataset(dataset,request,fields)

    def fetch(self, request):
        return self.fetch_bound(request).dataset
