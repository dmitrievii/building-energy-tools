"""R2.25 browser-owned language preference; no location or identity lookup."""
from pathlib import Path
from .locale import DEFAULT_LOCALE, SUPPORTED_LOCALES, LOCALE_STATE_KEY, get_locale, set_locale

AUTO = "auto"
PREFERENCE_KEY = "_ige_i18n_preference"
BROWSER_KEY = "_ige_i18n_browser_locale"
REVISION_KEY = "_ige_i18n_preference_revision"
ACK_KEY = "_ige_i18n_preference_ack"
HYDRATED_KEY = "_ige_i18n_browser_hydrated"
STORAGE_KEY = "ige.climate-analyzer.language.v1"
_AUTO_LABELS = {
    "en": "Automatic (browser language)",
    "de": "Automatisch (Browsersprache)",
    "es": "Automático (idioma del navegador)",
    "ru": "Автоматически (язык браузера)",
}


def automatic_label(locale):
    return _AUTO_LABELS[locale]


def valid_preference(value):
    return isinstance(value, str) and value in (AUTO, *SUPPORTED_LOCALES)


def match_languages(languages):
    for tag in languages:
        if isinstance(tag, str):
            code = tag.strip().lower().split("-")[0]
            if code in SUPPORTED_LOCALES:
                return code
    return DEFAULT_LOCALE


def header_locale(header):
    """Provisional browser HTTP preference, ordered by RFC quality weights."""
    ranked = []
    for order, entry in enumerate((header or "").split(",")):
        tag, *params = entry.strip().split(";")
        q = 1.0
        for parameter in params:
            name, sep, value = parameter.strip().partition("=")
            if name.lower() == "q":
                try:
                    q = float(value) if sep else 0
                except ValueError:
                    q = 0
        if 0 < q <= 1:
            ranked.append((-q, order, tag))
    return match_languages(tag for _, _, tag in sorted(ranked))


def preference(state):
    value = state.get(PREFERENCE_KEY)
    if valid_preference(value):
        return value
    # Preserve a locale already explicitly initialized in a running legacy session.
    return state.get(LOCALE_STATE_KEY, AUTO) if LOCALE_STATE_KEY in state else AUTO


def resolve(state):
    mode = preference(state)
    browser = state.get(BROWSER_KEY, DEFAULT_LOCALE)
    return set_locale(state, browser if mode == AUTO else mode)


def select_preference(state, mode):
    if not valid_preference(mode):
        raise ValueError("Invalid language preference")
    state[PREFERENCE_KEY] = mode
    state[REVISION_KEY] = state.get(REVISION_KEY, 0) + 1
    return resolve(state)


def initialize_state(state, header=""):
    if PREFERENCE_KEY not in state:
        state[PREFERENCE_KEY] = preference(state)
    if BROWSER_KEY not in state:
        state[BROWSER_KEY] = header_locale(header)
    return resolve(state)


def accept_browser(state, payload):
    """Initial hydration only; stale acknowledgements cannot undo manual clicks."""
    if not isinstance(payload, dict):
        return get_locale(state)
    browser = payload.get("browser_locale")
    mode = payload.get("mode")
    ack = payload.get("revision")
    if browser not in SUPPORTED_LOCALES or not valid_preference(mode) or type(ack) is not int:
        return get_locale(state)
    revision = state.get(REVISION_KEY, 0)
    if ack != revision:
        return get_locale(state)
    if not state.get(HYDRATED_KEY) and revision == 0:
        state[PREFERENCE_KEY] = mode
    state[HYDRATED_KEY] = True
    state[ACK_KEY] = ack
    state[BROWSER_KEY] = browser
    return resolve(state)


def initialize_language(st):
    """Run before the native menu and all translated content."""
    state = st.session_state
    context = getattr(st, "context", None)
    if context is None:
        # Lightweight fake shell / non-browser callers.
        return initialize_state(state)
    try:
        header = context.headers.get("Accept-Language", "")
    except (AttributeError, RuntimeError):
        header = ""
    initialize_state(state, header)
    from streamlit.components.v1 import declare_component
    bridge = declare_component("ige_climate_language_v1",
                               path=str(Path(__file__).with_name("browser_language")))
    revision = state.get(REVISION_KEY, 0)
    pending = revision > state.get(ACK_KEY, 0)
    payload = bridge(mode=preference(state) if pending else None,
                     revision=revision, default=None, key="_ige_i18n_browser_bridge")
    return accept_browser(state, payload)
