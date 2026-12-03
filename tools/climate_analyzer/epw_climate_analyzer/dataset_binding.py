"""Versioned sidecar for the existing numerical dataset; no frame conversion.

A calendar bin is a display/aggregation coordinate, not proof of a physical
measurement window. Original provider timestamp strings are not recoverable
from a legacy normalized DatetimeIndex; do not pretend otherwise.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
import pandas as pd

from .climate_model import CanonicalClimateDataset
from .provider_contract import ObservationRequest, Variable
from .temporal_contract import Resolution, ReferenceRole, calendar_bounds


@dataclass(frozen=True)
class FieldBinding:
    variable: Variable
    output_column: str
    quality_column: str | None = None

    def __post_init__(self):
        if not self.output_column:
            raise ValueError("Output column required")


@dataclass(frozen=True)
class BoundClimateDataset:
    dataset: CanonicalClimateDataset
    request: ObservationRequest
    fields: tuple[FieldBinding, ...]
    calendar_label_timezone: str = "UTC"
    schema_version: int = 1

    def __post_init__(self):
        if self.schema_version != 1:
            raise ValueError("Unknown metadata schema version")
        if not isinstance(self.dataset, CanonicalClimateDataset):
            raise TypeError("Existing canonical climate payload required")
        station = self.request.station
        if self.dataset.location.station_id != station.native_id or self.dataset.provenance.provider_station_id != station.native_id:
            raise ValueError("Returned station identity mismatch")
        if tuple(field.variable.native_id for field in self.fields) != self.request.variable_ids:
            raise ValueError("Returned variable binding mismatch")
        columns = self.dataset.data.columns
        output = [field.output_column for field in self.fields]
        if len(set(output)) != len(output) or not set(output).issubset(columns):
            raise ValueError("Ambiguous or missing returned field")
        for field in self.fields:
            if field.quality_column is not None and field.quality_column not in columns:
                raise ValueError("Missing selected quality column")
        index = self.dataset.data.index
        if index.tz is None:
            raise ValueError("Legacy UTC label index must be timezone aware")
        if not ((index >= pd.Timestamp(self.request.start_utc)) &
                (index < pd.Timestamp(self.request.end_utc))).all():
            raise ValueError("Provider returned labels outside request envelope")

    @property
    def resolution(self) -> Resolution:
        return self.request.station.collection.resolution

    @property
    def reference_label_origin(self) -> str:
        columns = self.dataset.data.attrs.get("provider_reference_label_columns", ())
        if columns and all(column in self.dataset.data.columns for column in columns):
            return "original provider reference labels retained in " + ", ".join(columns)
        raw_column = self.dataset.data.attrs.get("geosphere_raw_reference_label_column")
        if isinstance(raw_column, str) and raw_column in self.dataset.data.columns:
            return "original provider reference labels retained in " + raw_column
        return "legacy normalized reference labels; original provider strings not retained"

    @property
    def measurement_bounds_known(self) -> bool:
        return False

    def calendar_label_bounds(self, label: datetime) -> tuple[datetime, datetime]:
        """Return calendar bin edges, not measurement interval evidence.

        The caller may use these for a plot/calendar grid, never to multiply a
        provider mean by elapsed seconds without an independently proven window.
        """
        stamp = pd.Timestamp(label)
        if stamp.tz is None:
            raise ValueError("Aware label required")
        day = stamp.tz_convert(self.calendar_label_timezone).date()
        if self.resolution == Resolution.MONTHLY:
            day = day.replace(day=1)
        elif self.resolution == Resolution.ANNUAL:
            day = day.replace(month=1, day=1)
        elif self.resolution != Resolution.DAILY:
            raise ValueError("Not a calendar resolution")
        return calendar_bounds(self.resolution, day, timezone_name=self.calendar_label_timezone)
