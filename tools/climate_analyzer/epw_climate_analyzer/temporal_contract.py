"""R2.34A: source-independent temporal contract (additive, no runtime patching).

A reference label is not an interval boundary. Calendar periods are not fixed
minute counts. Unknown measurement bounds stay unknown.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from enum import Enum
from types import MappingProxyType
from zoneinfo import ZoneInfo


class Resolution(str, Enum):
    TEN_MINUTE = "10min"
    HOURLY = "hourly"
    DAILY = "daily"
    MONTHLY = "monthly"
    ANNUAL = "annual"


@dataclass(frozen=True)
class ResolutionSpec:
    key: Resolution
    fixed_minutes: int | None
    calendar_unit: str | None


RESOLUTIONS = MappingProxyType({
    Resolution.TEN_MINUTE: ResolutionSpec(Resolution.TEN_MINUTE, 10, None),
    Resolution.HOURLY: ResolutionSpec(Resolution.HOURLY, 60, None),
    Resolution.DAILY: ResolutionSpec(Resolution.DAILY, None, "day"),
    Resolution.MONTHLY: ResolutionSpec(Resolution.MONTHLY, None, "month"),
    Resolution.ANNUAL: ResolutionSpec(Resolution.ANNUAL, None, "year"),
})


def _utc(value: datetime) -> datetime:
    if not isinstance(value, datetime) or value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("An explicit aware timestamp is required")
    return value.astimezone(timezone.utc)


def _local_boundary(day: date, clock: time, zone: ZoneInfo) -> datetime:
    if clock.tzinfo is not None:
        raise ValueError("Boundary clock must be local civil time")
    naive = datetime.combine(day, clock)
    first = naive.replace(tzinfo=zone, fold=0)
    second = naive.replace(tzinfo=zone, fold=1)
    if first.utcoffset() != second.utcoffset():
        raise ValueError("Ambiguous or nonexistent local boundary; supply verified UTC bounds")
    if _utc(first).astimezone(zone).replace(tzinfo=None) != naive:
        raise ValueError("Nonexistent local boundary")
    return _utc(first)


def calendar_bounds(resolution: Resolution, period_start: date, *,
                    timezone_name: str, boundary_clock: time = time(0)) -> tuple[datetime, datetime]:
    """Compute half-open bounds ONLY for a documented calendar convention.

    Do not use this function to infer unknown source measurement windows.
    The caller must establish that the collection/parameter actually uses
    this calendar and boundary clock (including historical changes).
    """
    if not isinstance(period_start, date) or isinstance(period_start, datetime):
        raise ValueError("Calendar period must be a date")
    if resolution == Resolution.DAILY:
        end = period_start + timedelta(days=1)
    elif resolution == Resolution.MONTHLY:
        if period_start.day != 1:
            raise ValueError("Monthly period must begin on day one")
        y, m = period_start.year, period_start.month
        end = date(y + (m == 12), 1 if m == 12 else m + 1, 1)
    elif resolution == Resolution.ANNUAL:
        if (period_start.month, period_start.day) != (1, 1):
            raise ValueError("Annual period must begin on January one")
        end = date(period_start.year + 1, 1, 1)
    else:
        raise ValueError("Not a calendar resolution")
    zone = ZoneInfo(timezone_name)
    return _local_boundary(period_start, boundary_clock, zone), _local_boundary(end, boundary_clock, zone)


class ReferenceRole(str, Enum):
    START = "start"
    END = "end"
    INSTANT = "instant"
    PROVIDER_REFERENCE = "provider_reference"
    UNKNOWN = "unknown"


class BoundsEvidence(str, Enum):
    DOCUMENTED = "documented"
    EXPLICIT = "explicit"
    UNKNOWN = "unknown"


@dataclass(frozen=True)
class ObservationTime:
    """Original label, normalized reference and independently known bounds.

    Approximate display labels must never be treated as measurement bounds.
    Raw labels may have unknown clocks; in that case reference_utc is None.
    """
    resolution: Resolution
    raw_label: str
    reference_utc: datetime | None
    reference_role: ReferenceRole = ReferenceRole.UNKNOWN
    start_utc: datetime | None = None
    end_utc: datetime | None = None
    bounds_evidence: BoundsEvidence = BoundsEvidence.UNKNOWN
    evidence_reference: str = ""

    def __post_init__(self):
        if not isinstance(self.resolution, Resolution):
            raise ValueError("Unregistered resolution")
        if not isinstance(self.reference_role, ReferenceRole) or not isinstance(self.bounds_evidence, BoundsEvidence):
            raise ValueError("Unregistered temporal semantics")
        if not self.raw_label.strip():
            raise ValueError("Original provider label required")
        if self.reference_utc is not None:
            object.__setattr__(self, "reference_utc", _utc(self.reference_utc))
        if (self.start_utc is None) != (self.end_utc is None):
            raise ValueError("Both interval bounds or neither are required")
        if self.start_utc is None:
            if self.bounds_evidence != BoundsEvidence.UNKNOWN:
                raise ValueError("Known bounds require both endpoints")
            return
        if self.bounds_evidence == BoundsEvidence.UNKNOWN or not self.evidence_reference.strip():
            raise ValueError("Known interval requires evidence")
        start, end = _utc(self.start_utc), _utc(self.end_utc)
        if start >= end:
            raise ValueError("Nonpositive interval")
        fixed = RESOLUTIONS[self.resolution].fixed_minutes
        if fixed is not None and end-start != timedelta(minutes=fixed):
            raise ValueError("Inconsistent fixed interval duration")
        if self.reference_role == ReferenceRole.INSTANT:
            raise ValueError("Instantaneous measurement cannot have integration bounds")
        if self.reference_role == ReferenceRole.START and self.reference_utc != start:
            raise ValueError("Start reference does not match boundary")
        if self.reference_role == ReferenceRole.END and self.reference_utc != end:
            raise ValueError("End reference does not match boundary")
        object.__setattr__(self, "start_utc", start)
        object.__setattr__(self, "end_utc", end)

    @property
    def duration_seconds(self) -> float | None:
        if self.start_utc is None:
            return None
        return (self.end_utc - self.start_utc).total_seconds()
