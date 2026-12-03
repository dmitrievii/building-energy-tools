"""Opt-in runtime bridge for the existing GeoSphere source controls.

The existing UI and active climate ownership remain unchanged. Candidate
requests use one explicit provider registry and never fall back silently to
the permissive legacy transport.
"""
from __future__ import annotations

import os
import pandas as pd

from .geosphere_provider import GeoSphereAdapter, COLLECTIONS
from .provider_contract import ProviderRegistry, StationKey, ObservationRequest
from .temporal_contract import Resolution


CANDIDATE_ENV = "IGE_R234B_UNIVERSAL_GEOSPHERE"
RECEIPT_ATTR = "r234b_universal_binding"


def candidate_enabled():
    return os.environ.get(CANDIDATE_ENV) == "1"


def load_candidate(*, resource_id, station, start, end, metadata,
                   canonical_variables, supported_mapping, query_selector,
                   progress_callback=None, timeout_s=None):
    """Adapt the committed legacy request, with no automatic legacy fallback.

    Existing monthly API query dates are preserved exactly. The metadata
    envelope describes selected calendar labels, not physical measurement bounds.
    """
    matches = tuple(key for key in COLLECTIONS if key.collection == resource_id)
    if len(matches) != 1:
        raise ValueError("Unregistered universal GeoSphere resource")
    key = matches[0]
    if not canonical_variables:
        raise ValueError("An explicit measured variable selection is required")
    if key.resolution == Resolution.MONTHLY:
        physical = tuple(canonical_variables)
    else:
        # Legacy field-by-canonical semantics select the last provider alias.
        from . import geosphere as geo
        by_canonical = geo.resource_spec(resource_id).field_by_canonical
        physical = tuple(by_canonical[v].provider_name for v in canonical_variables)
    if not set(physical).issubset(supported_mapping):
        raise ValueError("Selected variable is not present in the admitted resource")
    query_parameters = tuple(query_selector(physical))
    flags = tuple(name for name in query_parameters if name not in physical)
    if tuple(name for name in query_parameters if name in physical) != physical:
        raise ValueError("Committed provider query does not match the selected variables")

    start, end = pd.Timestamp(start), pd.Timestamp(end)
    if start.tz is None or end.tz is None:
        raise ValueError("Explicit UTC request boundaries required")
    start, end = start.tz_convert("UTC"), end.tz_convert("UTC")
    # Existing UI supplies inclusive minute labels, not an exclusive boundary.
    stop = end + pd.Timedelta(minutes=1)
    if start > end:
        raise ValueError("Invalid inclusive request range")
    original_range = (start, end)
    if key.resolution == Resolution.MONTHLY:
        start = start.normalize().replace(day=1)
        stop = end.normalize().replace(day=1) + pd.DateOffset(months=1)
    else:
        minutes = 10 if key.resolution == Resolution.TEN_MINUTE else 60
        stop = end.floor(f"{minutes}min") + pd.Timedelta(minutes=minutes)

    def supplied_metadata(*, resource_id, timeout_s):
        if resource_id != key.collection:
            raise ValueError("Metadata resource mismatch")
        return metadata

    kwargs = {"metadata_loader": supplied_metadata, "progress_callback": progress_callback,
              "legacy_request_range": original_range,
              "committed_query_parameters": query_parameters}
    if timeout_s is not None:
        kwargs["timeout_s"] = timeout_s
    adapter = GeoSphereAdapter(**kwargs)
    registry = ProviderRegistry()
    registry.register(adapter)
    registry.admit(key)
    request = ObservationRequest(StationKey(key, str(station.station_id)), physical,
                                 start.to_pydatetime(), stop.to_pydatetime(), flags)
    bound = registry.fetch_bound(request)
    # Store only compact primitive metadata, not a second dataset reference.
    # This preserves the existing session-memory and source-activation contract.
    dataset = bound.dataset
    dataset.data.attrs[RECEIPT_ATTR] = {
        "schema_version": bound.schema_version,
        "provider": key.provider, "collection": key.collection,
        "resolution": key.resolution.value, "station_id": request.station.native_id,
        "request_start_utc": request.start_utc.isoformat(),
        "request_end_exclusive_utc": request.end_utc.isoformat(),
        "legacy_requested_start": original_range[0].isoformat(),
        "legacy_requested_end_inclusive": original_range[1].isoformat(),
        "calendar_label_timezone": bound.calendar_label_timezone,
        "reference_label_origin": bound.reference_label_origin,
        "measurement_bounds_known": bound.measurement_bounds_known,
        "fields": tuple({"native_id": f.variable.native_id,
                         "native_unit": f.variable.native_unit,
                         "statistic": f.variable.statistic.value,
                         "canonical_id": f.variable.canonical_id,
                         "output_column": f.output_column,
                         "quality_column": f.quality_column} for f in bound.fields),
    }
    return dataset
