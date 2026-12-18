"""Deterministic display formatting; no mutation of Python/OS locale."""
from datetime import date, datetime
from decimal import Decimal
from math import isfinite
from .locale import require_locale

# No grouping by default: existing English chart labels often omit it.
_SEPARATORS = {"en": (".", ","), "de": (",", "."), "es": (",", "."), "ru": (",", "\u202f")}


def format_number(value, *, locale: str, decimals: int = 1, grouping: bool = False) -> str:
    require_locale(locale)
    if isinstance(value, bool) or not isinstance(value, (int, float, Decimal)):
        raise TypeError("Expected a finite numeric display value")
    if not (value.is_finite() if isinstance(value, Decimal) else isinstance(value, int) or isfinite(value)):
        raise ValueError("Non-finite values need an explicit missing-data message")
    if type(decimals) is not int or not 0 <= decimals <= 12:
        raise ValueError("decimals must be an integer from 0 to 12")
    rendered = format(value, f"{',' if grouping else ''}.{decimals}f")
    if rendered.startswith("-") and not any(ch in "123456789" for ch in rendered):
        rendered = rendered[1:]
    if locale == "en":
        return rendered
    decimal_sep, group_sep = _SEPARATORS[locale]
    return rendered.translate(str.maketrans({".": decimal_sep, ",": group_sep}))


def format_date(value: date, *, locale: str, include_year: bool = True) -> str:
    require_locale(locale)
    if not isinstance(value, date):
        raise TypeError("Expected date or datetime")
    # Day-first format is intentional, including EN, following existing
    # climate interpretation convention. ISO machine exports stay unchanged.
    sep = "/" if locale == "es" else "."
    result = f"{value.day:02d}{sep}{value.month:02d}"
    return result + f"{sep}{value.year:04d}" if include_year else result


def format_datetime(value: datetime, *, locale: str, include_year: bool = False) -> str:
    require_locale(locale)
    if not isinstance(value, datetime):
        raise TypeError("Expected datetime")
    join = {"en": " at ", "de": " um ", "es": " a las ", "ru": " в "}[locale]
    return format_date(value, locale=locale, include_year=include_year) + join + f"{value.hour:02d}:{value.minute:02d}"
