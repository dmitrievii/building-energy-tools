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
    if column in TEMPERATURE_COLUMNS and route in ("Time series / Profile","Heat map","Duration curve","Histogram","Monthly boxplot","Monthly violin plot","Typical daily profile","Amplitude","Ridgeline plot"):
        return locale
    if column in MOISTURE_TEMPERATURES and route in ("Typical daily profile","Amplitude","Ridgeline plot"):
        return locale
    if column in MOISTURE_TEMPERATURES and route=="Time series / Profile":
        from ..profile_interpretation import canonical_profile_kind
        if canonical_profile_kind(route, str(fig.layout.title.text or "")) in ("profile","percentile"):
            return locale
    return "en"


def quantity_label(column, locale):
    key={"dry_bulb_temperature_c":"quantity.dry_bulb",
         "dry_bulb_temperature_min_c":"explorer.ground_min",
         "dry_bulb_temperature_max_c":"explorer.ground_max",
         "dew_point_temperature_c":"quantity.dew_point",
         "wet_bulb_temperature_c":"quantity.wet_bulb"}.get(column)
    return tr(key,locale=locale) if key else column


def moisture_context(df,column,locale):
    from ..humidity_findings import _coincident,T,WB,DP
    if column==DP:return tr("finding.moisture.dew_context",locale=locale)
    if column==WB:
        paired=_coincident(df,T,WB)
        return tr("finding.moisture.wet_context",locale=locale,depression=number((paired[T]-paired[WB]).median(),locale)) if not paired.empty else tr("finding.moisture.wet_context_only",locale=locale)
    return ""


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
