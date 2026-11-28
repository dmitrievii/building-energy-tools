"""Fail-closed semantic message and catalog validation."""
from collections.abc import Mapping
from string import Formatter
import json
import re
from .locale import SUPPORTED_LOCALES, require_locale

KEY = re.compile(r"[a-z][a-z0-9_]*(?:\.[a-z][a-z0-9_]*)+")
FIELD = re.compile(r"[a-z][a-z0-9_]*")
HTML = re.compile(r"<\s*/?\s*[a-zA-Z!]")
PLURALS = {"en": {"one", "other"}, "de": {"one", "other"},
           "es": {"one", "other"}, "ru": {"one", "few", "many", "other"}}
TYPES = {"text", "number", "count", "date", "datetime"}


def load_json(path):
    def no_duplicates(pairs):
        out = {}
        for key, value in pairs:
            if key in out:
                raise ValueError(f"Duplicate JSON key: {key}")
            out[key] = value
        return out
    with path.open(encoding="utf-8") as file:
        return json.load(file, object_pairs_hook=no_duplicates,
                         parse_constant=lambda value: (_ for _ in ()).throw(ValueError(f"Invalid JSON constant: {value}")))


def template_fields(template):
    if not isinstance(template, str) or not template.strip():
        raise ValueError("Expected non-empty text template")
    if HTML.search(template):
        raise ValueError("HTML markup is not permitted in plain-text catalogs")
    fields = set()
    for _, field, format_spec, conversion in Formatter().parse(template):
        if field is None:
            continue
        if not FIELD.fullmatch(field) or format_spec or conversion:
            raise ValueError("Only simple named placeholders are permitted")
        fields.add(field)
    return fields


def validate_schema(schema):
    if not isinstance(schema, Mapping) or not schema:
        raise ValueError("Empty or invalid message schema")
    for key, spec in schema.items():
        if not isinstance(key, str) or not KEY.fullmatch(key):
            raise ValueError(f"Invalid semantic key: {key}")
        if not isinstance(spec, Mapping) or set(spec) != {"kind", "fields", "status"}:
            raise ValueError(f"Invalid message specification: {key}")
        if spec["kind"] not in ("text", "plural") or spec["status"] not in ("draft_review", "example_only", "approved"):
            raise ValueError(f"Invalid kind or review status: {key}")
        fields = spec["fields"]
        if not isinstance(fields, Mapping) or any(not FIELD.fullmatch(k) or v not in TYPES for k, v in fields.items()):
            raise ValueError(f"Invalid typed fields: {key}")
        if spec["kind"] == "plural" and fields.get("count") != "count":
            raise ValueError(f"Plural message must define count: {key}")


def validate_catalog(catalog, schema, locale, *, allow_missing=False):
    require_locale(locale)
    if not isinstance(catalog, Mapping):
        raise ValueError("Catalog must be an object")
    missing, extra = set(schema) - set(catalog), set(catalog) - set(schema)
    if extra or (missing and not allow_missing):
        raise ValueError(f"{locale}: missing={sorted(missing)}, extra={sorted(extra)}")
    for key, value in catalog.items():
        spec = schema[key]
        if spec["kind"] == "plural":
            if not isinstance(value, Mapping) or set(value) != PLURALS[locale]:
                raise ValueError(f"{locale}:{key}: invalid plural categories")
            templates = value.values()
        else:
            templates = (value,)
        for template in templates:
            if template_fields(template) != set(spec["fields"]):
                raise ValueError(f"{locale}:{key}: placeholder mismatch")
    return tuple(sorted(missing))


def validate_all(catalogs, schema):
    validate_schema(schema)
    if set(catalogs) != set(SUPPORTED_LOCALES):
        raise ValueError("Exactly the four supported language catalogs are required")
    for locale, catalog in catalogs.items():
        validate_catalog(catalog, schema, locale)
