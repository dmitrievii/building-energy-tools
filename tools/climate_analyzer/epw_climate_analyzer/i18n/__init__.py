"""Independent presentation-localization core (R2.23 B; not wired into app.py)."""
from .locale import DEFAULT_LOCALE, SUPPORTED_LOCALES, LOCALE_STATE_KEY, get_locale, set_locale
from .translator import Translator, get_translator, tr
from .formatting import format_number, format_date, format_datetime

__all__ = ["DEFAULT_LOCALE", "SUPPORTED_LOCALES", "LOCALE_STATE_KEY",
           "get_locale", "set_locale", "Translator", "get_translator", "tr",
           "format_number", "format_date", "format_datetime"]
