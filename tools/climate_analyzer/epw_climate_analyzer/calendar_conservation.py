"""Diagnostic calendar aggregation; never claims provider equivalence implicitly."""
from dataclasses import dataclass
from datetime import date, timedelta
from math import fsum, isfinite


@dataclass(frozen=True)
class DerivedStatistic:
    value: float | None
    expected: int
    valid: int
    method: str
    missing: tuple[date, ...]


def _next_month(d):
    return date(d.year + (d.month == 12), 1 if d.month == 12 else d.month + 1, 1)


def expected_labels(start, stop, source, target):
    if type(start) is not date or type(stop) is not date or start >= stop:
        raise ValueError("An explicit positive date range is required")
    if target == "monthly":
        if start.day != 1 or stop != _next_month(start) or source != "daily":
            raise ValueError("Select one complete month of daily labels")
    elif target == "annual":
        if start.month != 1 or start.day != 1 or stop != date(start.year+1, 1, 1):
            raise ValueError("Select one complete calendar year")
        if source not in ("daily", "monthly"):
            raise ValueError("Unsupported source resolution")
    else:
        raise ValueError("Unsupported target resolution")
    labels = []
    cursor = start
    while cursor < stop:
        labels.append(cursor)
        cursor = cursor + timedelta(days=1) if source == "daily" else _next_month(cursor)
    return tuple(labels)


def derive(records, *, start, stop, source, target, method, weights=None):
    """Reduce one complete set of native reference labels, not physical windows.

    records: iterable of (date, numeric value or None). Rejected quality records
    must be represented by None by the caller. Missing/nonfinite inputs never
    become zero. Explicit weights are required for mean; no implicit annual
    weighting or assertion about the provider's calculation convention.
    """
    if method not in ("sum", "min", "max", "count_true", "weighted_mean"):
        raise ValueError("No generic reduction for this statistic")
    expected = expected_labels(start, stop, source, target)
    if method == "weighted_mean":
        if weights is None or set(weights) != set(expected):
            raise ValueError("Explicit weights for every source label required")
        if any(not isfinite(float(w)) or float(w) <= 0 for w in weights.values()):
            raise ValueError("Weights must be finite and positive")
    elif weights is not None:
        raise ValueError("Weights are only meaningful for weighted means")
    values = {}
    for key, raw in records:
        if key in values or key not in expected:
            raise ValueError("Duplicate or out-of-period label")
        if raw is None:
            value = None
        elif isinstance(raw, (int, float)):
            value = float(raw)
            if not isfinite(value):
                value = None
        else:
            raise ValueError("Non-numeric input; categorical codes are not quantities")
        if method == "count_true" and value is not None and value not in (0., 1.):
            raise ValueError("Event count requires a binary daily indicator")
        values[key] = value
    missing = tuple(key for key in expected if values.get(key) is None)
    if missing:
        return DerivedStatistic(None, len(expected), len(expected)-len(missing), method, missing)
    ordered = [values[key] for key in expected]
    if method in ("sum", "count_true"):
        result = fsum(ordered)
    elif method == "min":
        result = min(ordered)
    elif method == "max":
        result = max(ordered)
    else:
        w = [float(weights[key]) for key in expected]
        result = fsum(x*y for x,y in zip(ordered,w))/fsum(w)
    if not isfinite(result):
        raise ValueError("Nonfinite derived statistic")
    return DerivedStatistic(result, len(expected), len(expected), method, ())


def compare_native(derived, native, *, absolute_tolerance, equivalence_evidence=None):
    """Compare a diagnostic reduction with a provider statistic.

    Evidence must document same station/quantity, observation-window partition,
    weighting, quality treatment and rounding. Mere numeric agreement cannot
    prove equivalence. Caller supplies a predeclared absolute tolerance in the
    SAME unit. This function never admits a production parameter mapping.
    """
    tolerance = float(absolute_tolerance)
    if not isfinite(tolerance) or tolerance < 0:
        raise ValueError("Invalid tolerance")
    if derived.value is None or native is None or not isfinite(float(native)):
        return {"status": "INCOMPLETE", "residual": None}
    residual = derived.value-float(native)
    if not equivalence_evidence or not str(equivalence_evidence).strip():
        return {"status": "DIAGNOSTIC_ONLY", "residual": residual}
    return {"status": "PASS" if abs(residual) <= tolerance else "FAIL",
            "residual": residual}
