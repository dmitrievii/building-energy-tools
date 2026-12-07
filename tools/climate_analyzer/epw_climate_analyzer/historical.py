"""Provider-neutral preparation helpers for real historical climate datasets.

Provider-native observations remain intact for provenance, export and native
source diagnostics.  Ordinary scientific analysis uses one canonical hourly
representation.  Source timestamp timezone and building-analysis clock are
separate: hourly normalization happens on the provider timeline first, then the
same physical instants can be represented in local civil/standard time before
calendar columns and calendar-based analyses are evaluated.
"""

from __future__ import annotations

from hashlib import sha256
from pathlib import Path
from threading import RLock
import weakref
from .byte_cache import pool,MIB,MISS,estimate_bytes

import pandas as pd

from .analysis_clock import (
    SOURCE_TIME,
    AnalysisClockMode,
    add_calendar_columns,
    prepare_analysis_calendar,
)
from .canonical_hourly import CANONICAL_ANALYSIS_INTERVAL_MINUTES, canonical_hourly_analysis_frame
from .climate_model import CanonicalClimateDataset
from .decisions import add_degree_metrics
from .psychrometrics import DEFAULT_PRESSURE_PA, add_psychrometric_properties
from .psychrometric_consistency import reconcile_historical_psychrometrics
from .solar import ensure_solar_radiation_components


# Import-time fingerprint lets the runtime guard detect a redeployed module
# without disrupting the expensive, in-process canonical-hourly cache on reruns.
_RUNTIME_SOURCE_SHA256 = sha256(Path(__file__).read_bytes()).hexdigest()

_HOURLY_CACHE_LOCK = RLock()
from .byte_cache import session_pool

def _hourly_cache():
    return session_pool("historical_hourly",24*MIB,4)

def _native_cache():
    return session_pool("historical_native_diagnostics",12*MIB,2)


def _remove_identity_cache_entry(
    cache,
    cache_key: int,
) -> None:
    with _HOURLY_CACHE_LOCK:
        cache.pop_if(cache_key,lambda current:current[0]() is None)


def _canonical_hourly_for_dataset(dataset: CanonicalClimateDataset) -> pd.DataFrame:
    """Return cached canonical hourly physics on the original provider timeline."""
    key = id(dataset)
    cache=_hourly_cache()
    with _HOURLY_CACHE_LOCK:
        with cache.lock:
            cached = cache.get(key)
            generation=cache.generation
        if cached is not MISS and cached[0]() is dataset:
            return cached[1]

    canonical_columns = list(dataset.available_canonical_variables)
    source_frame = dataset.data[canonical_columns].copy()
    source_frame.attrs.update(dict(dataset.data.attrs))
    hourly = canonical_hourly_analysis_frame(
        source_frame,
        source_interval_minutes=dataset.temporal.native_interval_minutes,
    )

    cache_ref=weakref.ref(cache)
    def _remove(_reference, *, cache_key: int = key) -> None:
        owned=cache_ref()
        if owned is not None:_remove_identity_cache_entry(owned, cache_key)

    reference = weakref.ref(dataset, _remove)
    with _HOURLY_CACHE_LOCK:
        try:size=estimate_bytes(hourly)
        except (TypeError,ValueError,RecursionError):size=None
        if size is not None:cache.put(key,(reference,hourly),size+256,generation=generation)
    return hourly


def clear_historical_hourly_cache() -> None:
    """Clear process-local historical identity caches (primarily for tests)."""
    with _HOURLY_CACHE_LOCK:
        _hourly_cache().clear()
        _native_cache().clear()


def add_historical_calendar_columns(df: pd.DataFrame) -> pd.DataFrame:
    """Backward-compatible alias for source-neutral calendar-column creation."""
    return add_calendar_columns(df)


def _calendar_frame(
    df: pd.DataFrame,
    *,
    analysis_clock_mode: AnalysisClockMode,
    local_timezone_name: str | None,
    standard_utc_offset_hours: float | None,
    source_timezone_name: str | None,
) -> pd.DataFrame:
    return prepare_analysis_calendar(
        df,
        mode=analysis_clock_mode,
        local_timezone_name=local_timezone_name,
        standard_utc_offset_hours=standard_utc_offset_hours,
        source_timezone_name=source_timezone_name,
    )


def prepare_historical_native_diagnostic_frame(dataset: CanonicalClimateDataset) -> pd.DataFrame:
    """Return provider-native observations for source Data Quality.

    Diagnostics deliberately remain on the provider/source clock.  User-facing
    building analysis may use another clock, but a source gap at 12:10 UTC must
    still be audited as the actual provider timestamp rather than relabelled.
    """
    key = id(dataset)
    cache=_native_cache()
    with _HOURLY_CACHE_LOCK:
        with cache.lock:
            cached = cache.get(key)
            generation=cache.generation
        if cached is not MISS and cached[0]() is dataset:
            return cached[1]

    native = _calendar_frame(
        dataset.data,
        analysis_clock_mode=SOURCE_TIME,
        local_timezone_name=None,
        standard_utc_offset_hours=None,
        source_timezone_name=dataset.temporal.timezone_name,
    )
    source_minutes = int(dataset.temporal.native_interval_minutes)
    native.attrs["canonical_source_interval_minutes"] = source_minutes
    native.attrs["canonical_native_interval_minutes"] = source_minutes
    native.attrs["canonical_analysis_interval_minutes"] = CANONICAL_ANALYSIS_INTERVAL_MINUTES
    native.attrs["canonical_frame_role"] = "native-diagnostics"
    native.attrs["canonical_calendar_mode"] = dataset.temporal.calendar_mode
    native.attrs["canonical_timezone_name"] = dataset.temporal.timezone_name
    native.attrs["canonical_source_rows"] = int(len(dataset.data))

    cache_ref=weakref.ref(cache)
    def _remove(_reference, *, cache_key: int = key) -> None:
        owned=cache_ref()
        if owned is not None:_remove_identity_cache_entry(owned, cache_key)

    reference = weakref.ref(dataset, _remove)
    with _HOURLY_CACHE_LOCK:
        try:size=estimate_bytes(native)
        except (TypeError,ValueError,RecursionError):size=None
        if size is not None:cache.put(key,(reference,native),size+256,generation=generation)
    return native


def prepare_historical_native_analysis_frame(
    dataset: CanonicalClimateDataset,
    *,
    analysis_clock_mode: AnalysisClockMode = SOURCE_TIME,
    local_timezone_name: str | None = None,
    standard_utc_offset_hours: float | None = None,
    include_psychrometrics: bool = False,
    include_solar: bool = False,
    fallback_pressure_pa: float = DEFAULT_PRESSURE_PA,
) -> pd.DataFrame:
    """Prepare provider-native data for the Time Series page only.

    No temporal upsampling/downsampling is performed.  This function exists so
    sub-hourly observations can be inspected without forcing every climate chart
    to process the provider cadence.  Other analysis pages should use
    :func:`prepare_historical_analysis_frame`.
    """
    source = dataset.data.copy()
    data = _calendar_frame(
        source,
        analysis_clock_mode=analysis_clock_mode,
        local_timezone_name=local_timezone_name,
        standard_utc_offset_hours=standard_utc_offset_hours,
        source_timezone_name=dataset.temporal.timezone_name,
    )
    if include_psychrometrics:
        required = {"dry_bulb_temperature_c", "relative_humidity_pct"}
        if required.issubset(data.columns):
            data = add_psychrometric_properties(data, fallback_pressure_pa=float(fallback_pressure_pa))
            data = reconcile_historical_psychrometrics(data, fallback_pressure_pa=float(fallback_pressure_pa))
    if include_solar:
        data = ensure_solar_radiation_components(
            data,
            latitude=float(dataset.location.latitude),
            longitude=float(dataset.location.longitude),
            elevation_m=dataset.location.elevation_m,
            timezone_name=local_timezone_name,
        )
    source_minutes = int(dataset.temporal.native_interval_minutes)
    data.attrs["canonical_source_interval_minutes"] = source_minutes
    data.attrs["canonical_native_interval_minutes"] = source_minutes
    data.attrs["canonical_analysis_interval_minutes"] = source_minutes
    data.attrs["canonical_frame_role"] = "native-time-series"
    data.attrs["canonical_calendar_mode"] = dataset.temporal.calendar_mode
    data.attrs["canonical_timezone_name"] = dataset.temporal.timezone_name
    return data


def _prepare_historical_analysis_frame(
    dataset: CanonicalClimateDataset,
    *,
    include_psychrometrics: bool = False,
    calculate_inverse_psychrometrics: bool = True,
    include_solar: bool = False,
    fallback_pressure_pa: float = DEFAULT_PRESSURE_PA,
    pressure_override_pa: float | None = None,
    analysis_clock_mode: AnalysisClockMode = SOURCE_TIME,
    local_timezone_name: str | None = None,
    standard_utc_offset_hours: float | None = None,
) -> pd.DataFrame:
    """Prepare the canonical hourly frame used by ordinary analyses.

    Sub-hourly source values are normalized on the provider timeline first. Only
    after that physical aggregation is complete is the index represented in the
    selected analysis clock.  This prevents DST changes from creating malformed
    50/70-minute aggregation windows while ensuring occupancy, day/night and
    month-hour analyses use the intended local clock.
    """
    hourly = _canonical_hourly_for_dataset(dataset)
    data = _calendar_frame(
        hourly,
        analysis_clock_mode=analysis_clock_mode,
        local_timezone_name=local_timezone_name,
        standard_utc_offset_hours=standard_utc_offset_hours,
        source_timezone_name=dataset.temporal.timezone_name,
    )
    if "dry_bulb_temperature_c" in data.columns:
        data = add_degree_metrics(data)
    data.attrs["canonical_frame_role"] = "hourly-analysis"
    data.attrs["canonical_source_interval_minutes"] = int(dataset.temporal.native_interval_minutes)
    data.attrs["canonical_native_interval_minutes"] = CANONICAL_ANALYSIS_INTERVAL_MINUTES
    data.attrs["canonical_analysis_interval_minutes"] = CANONICAL_ANALYSIS_INTERVAL_MINUTES
    data.attrs["canonical_calendar_mode"] = dataset.temporal.calendar_mode
    data.attrs["canonical_timezone_name"] = dataset.temporal.timezone_name

    if pressure_override_pa is not None:
        pressure_override = float(pressure_override_pa)
        if not 30_000.0 <= pressure_override <= 120_000.0:
            raise ValueError("Historical psychrometric pressure override must be within 30000...120000 Pa.")
        data["atmospheric_station_pressure_pa"] = pressure_override

    if include_psychrometrics:
        required = {"dry_bulb_temperature_c", "relative_humidity_pct"}
        missing = sorted(required - set(data.columns))
        if missing:
            raise ValueError(
                "Psychrometric analysis requires canonical variables: " + ", ".join(missing)
            )
        if "atmospheric_station_pressure_pa" not in data.columns:
            data["atmospheric_station_pressure_pa"] = float(fallback_pressure_pa)
        data = add_psychrometric_properties(
            data,
            fallback_pressure_pa=float(fallback_pressure_pa),
            calculate_inverse=calculate_inverse_psychrometrics,
        )
        data = reconcile_historical_psychrometrics(data, fallback_pressure_pa=float(fallback_pressure_pa))

    if include_solar:
        data = ensure_solar_radiation_components(
            data,
            latitude=float(dataset.location.latitude),
            longitude=float(dataset.location.longitude),
            elevation_m=dataset.location.elevation_m,
            timezone_name=local_timezone_name,
        )

    data.attrs["canonical_native_interval_minutes"] = CANONICAL_ANALYSIS_INTERVAL_MINUTES
    data.attrs["canonical_analysis_interval_minutes"] = CANONICAL_ANALYSIS_INTERVAL_MINUTES
    data.attrs["canonical_source_interval_minutes"] = int(dataset.temporal.native_interval_minutes)
    data.attrs["canonical_frame_role"] = "hourly-analysis"
    data.attrs["canonical_calendar_mode"] = dataset.temporal.calendar_mode
    data.attrs["canonical_timezone_name"] = dataset.temporal.timezone_name
    return data


def prepare_historical_analysis_frame(
    dataset: CanonicalClimateDataset,
    *,
    include_psychrometrics: bool = False,
    calculate_inverse_psychrometrics: bool = True,
    include_solar: bool = False,
    fallback_pressure_pa: float = DEFAULT_PRESSURE_PA,
    pressure_override_pa: float | None = None,
    analysis_clock_mode: AnalysisClockMode = SOURCE_TIME,
    local_timezone_name: str | None = None,
    standard_utc_offset_hours: float | None = None,
) -> pd.DataFrame:
    """Reuse exact prepared scientific results for the current activated source."""
    from .scientific_cache import frame
    options=dict(include_psychrometrics=include_psychrometrics,
        calculate_inverse_psychrometrics=calculate_inverse_psychrometrics,
        include_solar=include_solar,fallback_pressure_pa=fallback_pressure_pa,
        pressure_override_pa=pressure_override_pa,analysis_clock_mode=analysis_clock_mode,
        local_timezone_name=local_timezone_name,standard_utc_offset_hours=standard_utc_offset_hours)
    return frame(dataset,"historical_preparation",tuple(options.items()),
        lambda:_prepare_historical_analysis_frame(dataset,**options))
