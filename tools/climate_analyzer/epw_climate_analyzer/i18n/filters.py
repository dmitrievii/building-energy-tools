"""F5 source-neutral temporal filter presentation. Canonical values never change."""
from .locale import get_locale
from .translator import tr
from .formatting import format_date

_OPTIONS = {
    "All available": "all", "Year": "year", "Custom": "custom",
    "Chronological": "chronological", "Calendar profile": "calendar",
    "Interannual overlay": "overlay",
}

def filter_text(state, key, **values):
    return tr("filters." + key, locale=get_locale(state), **values)

def filter_option(state, value):
    return filter_text(state, _OPTIONS[value])

def filter_month(state, month_index):
    return tr(f"calendar.month_{int(month_index)}_short", locale=get_locale(state))

def filter_timestamp(state, value):
    if value is None:
        return ""
    return format_date(value, locale=get_locale(state)) + f" {value.hour:02d}:{value.minute:02d}"

def filter_summary_text(state, spec):
    mode=spec.get("range_mode", "All available")
    if mode=="Year":
        label=str(spec.get("year", "")) or filter_option(state, mode)
    elif mode=="Custom":
        label=filter_timestamp(state, spec.get("start"))+" → "+filter_timestamp(state, spec.get("end"))
    else:
        label=filter_option(state, mode)
    months=spec.get("months", ())
    hours=spec.get("hours")
    label+=" · "+(filter_text(state, "all_months") if len(months)==12 else filter_text(state, "month_count", count=str(len(months))))
    if hours:
        label+=f" · {min(hours):02d}–{max(hours):02d} h"
    return label
