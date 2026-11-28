"""Structured scientific presentation from existing statistical intermediates.

No English prose parsing and no scientific calculation changes.
"""
from .translator import tr
from .formatting import format_number
from .explorer import label, calendar_label

TEMPERATURE_COLUMNS = frozenset(("dry_bulb_temperature_c","dry_bulb_temperature_min_c","dry_bulb_temperature_max_c"))
MOISTURE_TEMPERATURES = frozenset(("dew_point_temperature_c","wet_bulb_temperature_c"))
NARRATIVE_LOCALE = "ige_i18n_interpretation_locale"


def admitted_locale(df, column, route, locale, fig=None):
    if locale == "en" or str(df.attrs.get("canonical_native_resolution","")).lower()=="monthly":
        return "en"
    if column in TEMPERATURE_COLUMNS and route in ("Time series / Profile","Heat map","Duration curve","Histogram","Monthly boxplot","Monthly violin plot"):
        # Keep the whole canonical narrative if the design-quantile note is
        # active, until its complete engineering wording is reviewed.
        if route=="Duration curve" and fig is not None and any(t.name=="Quantiles" for t in fig.data):
            return "en"
        return locale
    if column in MOISTURE_TEMPERATURES and route=="Time series / Profile":
        from ..profile_interpretation import canonical_profile_kind
        if canonical_profile_kind(route, str(fig.layout.title.text or "")) in ("profile","percentile"):
            return locale
    return "en"


def message(key, locale, **values):
    return tr(key,locale=locale,**values)


def number(value, locale):
    return format_number(float(value),locale=locale,decimals=1,grouping=True)


def hours(value, locale):
    return format_number(float(value),locale=locale,decimals=0 if float(value).is_integer() else 1,grouping=True)


def threshold(value, locale):
    return f"{float(value):g}".replace(".","," if locale!="en" else ".")


def when(value, locale):
    # Source-calendar formatter already resolved the time coordinate.
    text=calendar_label(str(value),locale)
    if " at " in text:
        text=text.replace(" at ",{"de":" um ","es":" a las ","ru":" в ","en":" at "}[locale])
    return text


def mark_narrative(fig, locale):
    if locale!="en":
        meta=dict(fig.layout.meta or {})
        meta[NARRATIVE_LOCALE]=locale
        fig.update_layout(meta=meta)
    return fig
