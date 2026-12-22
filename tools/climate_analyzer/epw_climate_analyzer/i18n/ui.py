"""R2.23 C: small session-owned UI presentation adapter.

Language choices never replace canonical page/source option values.
No Streamlit import or process-global active locale.
"""
from .locale import get_locale, SUPPORTED_LOCALES
from .translator import tr
from .flag_icons import language_flag_css
from .browser_locale import (AUTO, automatic_label, initialize_language,
                             preference, select_preference)

LANGUAGE_WIDGET_KEY = "_ige_i18n_language"
LANGUAGE_NAMES = {"en": "English", "de": "Deutsch", "es": "Español", "ru": "Русский"}

GROUP_MESSAGES = {
    "Climate source": "nav.group.source", "Overview": "nav.group.overview",
    "Climate": "nav.group.climate", "Explore": "nav.group.explore",
    "Design": "nav.group.design", "Report": "nav.group.report",
}
PAGE_MESSAGES = {
    "Temperature": "nav.temperature", "Humidity and Psychrometrics": "nav.humidity", "Psychrometrics": "nav.psychrometrics",
    "Solar and Radiation": "nav.solar", "Wind and Ventilation": "nav.wind",
    "Sky and Daylight": "nav.sky", "Precipitation and Snow": "nav.precipitation",
    "Time Series and Overlay": "nav.time_series", "Climate Anomalies": "nav.anomalies",
    "Compare Climates": "nav.compare", "Data Quality": "nav.quality",
    "Natural Ventilation": "nav.ventilation", "Shading analysis": "nav.shading",
    "HVAC and Passive Design": "nav.hvac", "Outdoor Thermal Comfort": "nav.comfort",
    "Climate File Source": "nav.group.source", "Overview": "nav.group.overview", "Report": "nav.group.report",
}
SOURCE_MESSAGES = {
    "Upload EPW": "source.mode.upload", "Find climate": "source.mode.find",
    "GeoSphere Austria": "source.mode.geosphere", "Generate climate": "source.mode.generate",
}


def ui_text(state, key, **values):
    return tr(key, locale=get_locale(state), **values)


def group_label(group, locale):
    return tr(GROUP_MESSAGES[group], locale=locale)


def page_label(page, locale):
    return tr(PAGE_MESSAGES[page], locale=locale)


def source_label(source, locale):
    return tr(SOURCE_MESSAGES[source], locale=locale)


def _choose_language(state, locale):
    locale = select_preference(state, locale)
    # Retain the former radio state key as a scalar compatibility mirror.
    state[LANGUAGE_WIDGET_KEY] = locale


def render_language_selector(st, title="Climate Analyzer"):
    """Title and compact native popover; callback commits only locale state."""
    state = st.session_state
    initialize_language(st)
    locale = get_locale(state)
    state[LANGUAGE_WIDGET_KEY] = locale
    # Style-only HTML is placed in the event container by Streamlit, not the sidebar grid.
    if callable(getattr(st, "html", None)):
        st.html(language_flag_css(locale))
    header = st.sidebar.container(key="_ige_language_header")
    title_area, action_area = header.columns([3, 1.25], gap="small", vertical_alignment="center")
    title_area.markdown("### " + title)
    menu = action_area.popover(locale.upper(), use_container_width=True)
    auto_label = automatic_label(locale)
    if preference(state) == AUTO:
        auto_label += " ✓"
    menu.button(auto_label, key="_ige_i18n_choose_auto", use_container_width=True,
                on_click=_choose_language, args=(state, AUTO))
    for code in SUPPORTED_LOCALES:
        label = LANGUAGE_NAMES[code]
        if code == preference(state):
            label += " ✓"
        menu.button(label, key=f"_ige_i18n_choose_{code}", use_container_width=True,
                    on_click=_choose_language, args=(state, code))
    # Residual linguistic review is documented in the release evidence, not
    # repeated as a long sidebar banner for every non-English locale.
    return get_locale(state)
