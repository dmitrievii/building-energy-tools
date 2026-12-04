"""R2.34A: explicit measured-provider contract, independent of UI and engines.

Registration describes a real source, not a production admission. The registry
does not fetch data on import, patch legacy modules, or infer missing coverage.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from typing import Protocol, Iterable, TYPE_CHECKING

from .temporal_contract import Resolution, ReferenceRole, _utc

if TYPE_CHECKING:
    from .climate_model import CanonicalClimateDataset


def _identifier(value: str) -> None:
    if not isinstance(value, str) or not value.strip() or value != value.strip():
        raise ValueError("Nonempty, trimmed native identifier required")


@dataclass(frozen=True)
class CollectionKey:
    provider: str
    collection: str
    resolution: Resolution

    def __post_init__(self):
        _identifier(self.provider)
        _identifier(self.collection)
        if not isinstance(self.resolution, Resolution):
            raise ValueError("Unregistered resolution")


@dataclass(frozen=True)
class StationKey:
    collection: CollectionKey
    native_id: str

    def __post_init__(self):
        if not isinstance(self.collection, CollectionKey):
            raise ValueError("Collection identity required")
        _identifier(self.native_id)


@dataclass(frozen=True)
class Station:
    key: StationKey
    name: str
    latitude: float
    longitude: float
    physical_station_key: str | None = None

    def __post_init__(self):
        _identifier(self.name)
        if not (-90 <= self.latitude <= 90 and -180 <= self.longitude <= 180):
            raise ValueError("Invalid WGS84 position")
        if self.physical_station_key is not None:
            _identifier(self.physical_station_key)


class Evidence(str, Enum):
    RESOURCE = "L0"
    STATION = "L1"
    ARCHIVE = "L2"
    PARAMETER = "L3"
    OBSERVED = "L4"


class Statistic(str, Enum):
    INSTANT = "instant"
    MEAN = "mean"
    SUM = "sum"
    MIN = "min"
    MAX = "max"
    COUNT = "count"
    DURATION = "duration"
    CIRCULAR_MEAN = "circular_mean"
    PAIRED_MAX_DIRECTION = "paired_max_direction"
    PROVIDER_DEFINED = "provider_defined"


@dataclass(frozen=True)
class Variable:
    native_id: str
    native_unit: str
    statistic: Statistic
    reference_role: ReferenceRole
    canonical_id: str | None = None
    semantics_reference: str = ""

    def __post_init__(self):
        _identifier(self.native_id)
        _identifier(self.native_unit)
        if not isinstance(self.statistic, Statistic) or not isinstance(self.reference_role, ReferenceRole):
            raise ValueError("Unregistered variable semantics")
        if self.canonical_id is not None:
            _identifier(self.canonical_id)
            if not self.semantics_reference.strip():
                raise ValueError("Canonical mapping requires scientific evidence")


@dataclass(frozen=True)
class Coverage:
    station: StationKey
    variable_id: str | None
    start_utc: datetime | None
    end_utc: datetime | None
    evidence: Evidence
    source_reference: str
    valid_records: int | None = None
    expected_records: int | None = None

    def __post_init__(self):
        if not isinstance(self.evidence, Evidence):
            raise ValueError("Unregistered coverage evidence")
        if self.variable_id is not None:
            _identifier(self.variable_id)
        _identifier(self.source_reference)
        if (self.start_utc is None) != (self.end_utc is None):
            raise ValueError("Supply both coverage endpoints or neither")
        if self.start_utc is not None:
            start, end = _utc(self.start_utc), _utc(self.end_utc)
            if start >= end:
                raise ValueError("Invalid half-open coverage range")
            object.__setattr__(self, "start_utc", start)
            object.__setattr__(self, "end_utc", end)
        if self.evidence in (Evidence.PARAMETER, Evidence.OBSERVED) and self.variable_id is None:
            raise ValueError("Parameter-level evidence requires a native variable ID")
        if self.evidence == Evidence.OBSERVED:
            if self.start_utc is None or self.valid_records is None:
                raise ValueError("Observed coverage needs a verified interval and valid count")
        elif self.valid_records is not None or self.expected_records is not None:
            raise ValueError("Metadata alone cannot establish observation counts")
        for count in (self.valid_records, self.expected_records):
            if count is not None and (type(count) is not int or count < 0):
                raise ValueError("Invalid coverage count")
        if self.expected_records is not None and self.valid_records > self.expected_records:
            raise ValueError("Valid count exceeds expected count")

    @property
    def fraction(self) -> float | None:
        if self.valid_records is None or not self.expected_records:
            return None
        return self.valid_records / self.expected_records


@dataclass(frozen=True)
class ObservationRequest:
    station: StationKey
    variable_ids: tuple[str, ...]
    start_utc: datetime
    end_utc: datetime
    quality_flag_ids: tuple[str, ...] = ()

    def __post_init__(self):
        if not isinstance(self.quality_flag_ids, tuple):
            raise ValueError("Immutable quality flag selection required")
        for flag in self.quality_flag_ids:
            _identifier(flag)
        if len(set(self.quality_flag_ids)) != len(self.quality_flag_ids):
            raise ValueError("Duplicate requested quality flag")
        if not isinstance(self.variable_ids, tuple) or not self.variable_ids:
            raise ValueError("Explicit nonempty immutable variable selection required")
        for value in self.variable_ids:
            _identifier(value)
        if len(set(self.variable_ids)) != len(self.variable_ids):
            raise ValueError("Duplicate requested variable")
        start, end = _utc(self.start_utc), _utc(self.end_utc)
        if start >= end:
            raise ValueError("Invalid half-open request range")
        object.__setattr__(self, "start_utc", start)
        object.__setattr__(self, "end_utc", end)


class ProviderAdapter(Protocol):
    provider_id: str

    def collections(self) -> Iterable[CollectionKey]: ...
    def stations(self, collection: CollectionKey) -> Iterable[Station]: ...
    def variables(self, station: StationKey) -> Iterable[Variable]: ...
    def coverage(self, station: StationKey) -> Iterable[Coverage]: ...
    def estimate_records(self, request: ObservationRequest) -> int | None: ...
    def fetch(self, request: ObservationRequest) -> CanonicalClimateDataset: ...


class ProviderRegistry:
    """Explicit instance-owned routing; no mutable global adapter bindings.

    Admission is collection-specific. Merely registering an adapter never
    activates a new public data source.
    """
    def __init__(self):
        self._adapters: dict[str, ProviderAdapter] = {}
        self._collections: dict[CollectionKey, ProviderAdapter] = {}
        self._admitted: set[CollectionKey] = set()

    def register(self, adapter: ProviderAdapter) -> None:
        provider = adapter.provider_id
        _identifier(provider)
        if provider in self._adapters:
            raise ValueError("Duplicate provider registration")
        keys = tuple(adapter.collections())
        if not keys or len(set(keys)) != len(keys):
            raise ValueError("Empty or duplicate collection registration")
        if any(not isinstance(key, CollectionKey) or key.provider != provider for key in keys):
            raise ValueError("Collection/provider identity mismatch")
        self._adapters[provider] = adapter
        self._collections.update({key: adapter for key in keys})

    def admit(self, key: CollectionKey) -> None:
        if key not in self._collections:
            raise KeyError("Unknown collection")
        self._admitted.add(key)

    def collections(self, *, admitted_only: bool = True) -> tuple[CollectionKey, ...]:
        keys = self._admitted if admitted_only else self._collections
        return tuple(sorted(keys, key=lambda k: (k.provider, k.collection, k.resolution.value)))

    def resolve(self, key: CollectionKey) -> ProviderAdapter:
        if key not in self._admitted:
            raise PermissionError("Collection is not admitted")
        return self._collections[key]

    def _validated_adapter(self, request: ObservationRequest) -> ProviderAdapter:
        adapter = self.resolve(request.station.collection)
        # Match the full native station key, never a station name or bare ID.
        matches = [station for station in adapter.stations(request.station.collection)
                   if station.key == request.station]
        if len(matches) != 1:
            raise ValueError("Station identity is not uniquely admitted")
        ids = [variable.native_id for variable in adapter.variables(request.station)]
        if len(set(ids)) != len(ids):
            raise ValueError("Ambiguous native variable registry")
        if not set(request.variable_ids).issubset(ids):
            raise ValueError("Unknown requested variable")
        return adapter

    def fetch(self, request: ObservationRequest) -> CanonicalClimateDataset:
        return self._validated_adapter(request).fetch(request)

    def fetch_bound(self, request: ObservationRequest):
        """Versioned metadata route; legacy adapters are not implicitly upgraded."""
        adapter = self._validated_adapter(request)
        fetch = getattr(adapter, "fetch_bound", None)
        if not callable(fetch):
            raise NotImplementedError("Adapter has no qualified metadata binding")
        return fetch(request)
