"""Conservative calendar aggregation of explicitly qualified statistics.

No provider field is admitted by this module. The caller must establish the
physical statistic, coverage, compatible observation windows and weights.
Dates are reference-period labels, not physical durations.
"""
from dataclasses import dataclass
from datetime import date, timedelta
from enum import Enum
from math import fsum, isfinite


class Operator(str, Enum):
    SUM = "sum"
    MIN = "min"
    MAX = "max"
    WEIGHTED_MEAN = "weighted_mean"


@dataclass(frozen=True)
class AggregationRule:
    operator: Operator
    unit: str
    evidence: str

    def __post_init__(self):
        if not isinstance(self.operator, Operator):
            raise ValueError("Explicit supported operator required")
        if not self.unit.strip() or not self.evidence.strip():
            raise ValueError("Unit and scientific evidence required")


@dataclass(frozen=True)
class PeriodValue:
    label: date
    value: float | None
    weight: float | None = None


@dataclass(frozen=True)
class Aggregate:
    value: float | None
    expected: int
    valid: int
    weight: float | None


def _next(label, resolution):
    if resolution == "daily":
        return label + timedelta(days=1)
    if resolution == "monthly" and label.day == 1:
        return date(label.year + (label.month == 12), label.month % 12 + 1, 1)
    raise ValueError("Unsupported or unaligned source label")


def aggregate_complete(records, *, start, stop, source_resolution, rule):
    """Aggregate one complete target month or year, never a partial period.

    Monthly inputs may only form a year. Missing/nonfinite inputs produce
    no qualified aggregate. A mean needs explicit positive weights; calendar
    days are NOT silently substituted for measurement or sample counts.
    """
    if type(start) is not date or type(stop) is not date or start.day != 1:
        raise ValueError("Aligned calendar date bounds required")
    month_end = _next(start, "monthly")
    year_end = date(start.year+1, 1, 1) if start.month == 1 else None
    if stop != month_end and stop != year_end:
        raise ValueError("Target must be one complete calendar month or year")
    if source_resolution not in ("daily", "monthly"):
        raise ValueError("Unsupported source resolution")
    if source_resolution == "monthly" and stop != year_end:
        raise ValueError("Monthly input requires a complete target year")
    if not isinstance(rule, AggregationRule):
        raise ValueError("Explicit aggregation rule required")
    expected = []
    cursor = start
    while cursor < stop:
        expected.append(cursor)
        cursor = _next(cursor, source_resolution)
    seen = {}
    allowed = set(expected)
    for record in records:
        if type(record.label) is not date or record.label not in allowed or record.label in seen:
            raise ValueError("Unexpected or duplicate source period")
        if record.value is not None and type(record.value) not in (int, float):
            raise ValueError("Numeric values or explicit missing values required")
        seen[record.label] = record
    valid = [seen[label] for label in expected if label in seen
             and seen[label].value is not None and isfinite(seen[label].value)]
    if len(valid) != len(expected):
        return Aggregate(None, len(expected), len(valid), None)
    values = [record.value for record in valid]
    total_weight = None
    if rule.operator == Operator.SUM:
        value = fsum(values)
    elif rule.operator == Operator.MIN:
        value = min(values)
    elif rule.operator == Operator.MAX:
        value = max(values)
    else:
        weights = [record.weight for record in valid]
        if any(type(w) not in (int, float) or not isfinite(w) or w <= 0 for w in weights):
            raise ValueError("Weighted mean requires verified positive weights")
        total_weight = fsum(weights)
        value = fsum(v*(w/total_weight) for v,w in zip(values,weights))
    if not isfinite(value):
        raise ValueError("Nonfinite result")
    return Aggregate(value,len(expected),len(valid),total_weight)
