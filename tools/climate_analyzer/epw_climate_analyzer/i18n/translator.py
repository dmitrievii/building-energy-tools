"""Immutable message catalogs and explicit locale rendering.

This module does not import Streamlit, scientific modules or user state.
Each Translator holds only a locale and immutable shared catalog data.
"""
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from functools import lru_cache
from pathlib import Path
from types import MappingProxyType
from .locale import DEFAULT_LOCALE, require_locale
from .formatting import format_number, format_date, format_datetime
from .validation import load_json, validate_schema, validate_catalog, validate_all

_ROOT = Path(__file__).resolve().parent


def freeze(value):
    if isinstance(value, dict):
        return MappingProxyType({k: freeze(v) for k, v in value.items()})
    return value


@lru_cache(maxsize=1)
def _resources():
    from .locale import SUPPORTED_LOCALES
    schema = load_json(_ROOT / "message_schema.json")
    catalogs = {locale: load_json(_ROOT / "catalogs" / f"{locale}.json")
                for locale in SUPPORTED_LOCALES}
    validate_all(catalogs, schema)
    return freeze(schema), freeze(catalogs)


def plural_category(count, locale):
    require_locale(locale)
    if isinstance(count, bool) or not isinstance(count, (int, Decimal)):
        raise TypeError("Plural count requires int or Decimal")
    if isinstance(count, Decimal) and not count.is_finite():
        raise ValueError("Count must be finite")
    if count < 0:
        raise ValueError("Count cannot be negative")
    # Explicit decimal fractional form for counts; integer messages preserve
    # visible integer semantics. Russian distinguishes one/few/many/other.
    if isinstance(count, Decimal) and count.as_tuple().exponent < 0:
        return "other"
    n = int(count)
    if locale == "ru":
        if n % 10 == 1 and n % 100 != 11:
            return "one"
        if n % 10 in (2, 3, 4) and n % 100 not in (12, 13, 14):
            return "few"
        return "many"
    return "one" if n == 1 else "other"


def _display(value, kind, locale, decimals):
    if kind == "text":
        if not isinstance(value, str):
            raise TypeError("Expected text parameter")
        return value
    if kind == "number":
        return format_number(value, locale=locale, decimals=decimals)
    if kind == "count":
        plural_category(value, locale)
        digits = max(0, -value.as_tuple().exponent) if isinstance(value, Decimal) else 0
        return format_number(value, locale=locale, decimals=digits)
    if kind == "date":
        if not isinstance(value, date) or isinstance(value, datetime):
            raise TypeError("Expected date parameter")
        return format_date(value, locale=locale)
    if kind == "datetime":
        return format_datetime(value, locale=locale)
    raise ValueError(f"Unsupported parameter type: {kind}")


@dataclass(frozen=True)
class Translator:
    locale: str
    schema: Mapping
    catalog: Mapping
    english: Mapping
    allow_fallback: bool = False

    def __post_init__(self):
        require_locale(self.locale)
        # Custom catalog callers cannot mutate a live translator afterwards.
        # Recursively copy even nested mapping proxies (typed field specs).
        def deep_copy(value):
            if isinstance(value, Mapping):
                return {k: deep_copy(v) for k, v in value.items()}
            return value
        schema = deep_copy(self.schema)
        catalog = deep_copy(self.catalog)
        english = deep_copy(self.english)
        validate_schema(schema)
        validate_catalog(english, schema, DEFAULT_LOCALE)
        validate_catalog(catalog, schema, self.locale, allow_missing=self.allow_fallback)
        object.__setattr__(self, "schema", freeze(schema))
        object.__setattr__(self, "catalog", freeze(catalog))
        object.__setattr__(self, "english", freeze(english))

    @property
    def missing_keys(self):
        return tuple(sorted(set(self.schema) - set(self.catalog)))

    def render(self, key: str, *, decimals: int = 1, **values) -> str:
        if key not in self.schema:
            raise KeyError(f"Unknown message key: {key}")
        spec = self.schema[key]
        if set(values) != set(spec["fields"]):
            raise ValueError(f"{key}: expected fields {sorted(spec['fields'])}")
        locale = self.locale
        if key in self.catalog:
            template = self.catalog[key]
        elif self.allow_fallback:
            locale = DEFAULT_LOCALE
            template = self.english[key]
        else:
            raise KeyError(f"Missing message: {self.locale}:{key}")
        # Render the whole fallback message in English, not hybrid locale.
        if spec["kind"] == "plural":
            template = template[plural_category(values["count"], locale)]
        formatted = {name: _display(values[name], kind, locale, decimals)
                     for name, kind in spec["fields"].items()}
        return template.format_map(formatted)


@lru_cache(maxsize=4)
def get_translator(locale: str) -> Translator:
    require_locale(locale)
    schema, catalogs = _resources()
    return Translator(locale, schema, catalogs[locale], catalogs[DEFAULT_LOCALE])


def tr(key: str, *, locale: str, decimals: int = 1, **values) -> str:
    return get_translator(locale).render(key, decimals=decimals, **values)
