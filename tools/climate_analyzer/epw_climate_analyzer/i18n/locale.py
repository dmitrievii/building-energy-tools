"""Locale selection is an explicit value, never process-wide mutable state."""
from collections.abc import Mapping, MutableMapping

DEFAULT_LOCALE = "en"
SUPPORTED_LOCALES = ("en", "de", "es", "ru")
LOCALE_STATE_KEY = "_ige_i18n_locale"


def require_locale(locale: str) -> str:
    if not isinstance(locale, str) or locale not in SUPPORTED_LOCALES:
        raise ValueError(f"Unsupported locale: {locale!r}")
    return locale


def get_locale(state: Mapping) -> str:
    return require_locale(state.get(LOCALE_STATE_KEY, DEFAULT_LOCALE))


def set_locale(state: MutableMapping, locale: str) -> str:
    locale = require_locale(locale)
    state[LOCALE_STATE_KEY] = locale
    return locale
