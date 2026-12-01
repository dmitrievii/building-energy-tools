"""R2.25 HF1: packaged vector flag decoration for native language controls.

The plain text button label remains the accessible name. No emoji fonts,
remote assets, DOM scripting or change to language preference ownership.
"""
from functools import lru_cache
from pathlib import Path
from urllib.parse import quote

from .locale import require_locale, SUPPORTED_LOCALES

ASSET_ROOT = Path(__file__).with_name("flags")
TRIGGER = '.st-key-_ige_language_header [data-testid="stPopoverButton"] p'


@lru_cache(maxsize=4)
def flag_uri(locale):
    locale = require_locale(locale)
    svg = (ASSET_ROOT / (locale + ".svg")).read_text(encoding="utf-8").strip()
    return "data:image/svg+xml," + quote(svg, safe="")


def option_selector(locale):
    return f".st-key-_ige_i18n_choose_{require_locale(locale)} button p"


def language_flag_css(locale):
    """Style only the language controls; all interactive elements stay native."""
    selectors = [(TRIGGER, flag_uri(locale))]
    selectors.extend((option_selector(code), flag_uri(code)) for code in SUPPORTED_LOCALES)
    common = ",\n".join(selector + "::before" for selector, _ in selectors)
    rules = [common + """ {
        content: "";
        display: inline-block;
        width: 1.25rem;
        height: .84rem;
        margin-inline-end: .32rem;
        vertical-align: -.12rem;
        background-size: 100% 100%;
        background-position: center;
        background-repeat: no-repeat;
        border-radius: 2px;
        outline: 1px solid rgba(128,128,128,.40);
        outline-offset: -1px;
        box-sizing: border-box;
    }"""]
    for selector, uri in selectors:
        rules.append(f'{selector}::before {{ background-image: url("{uri}"); }}')
    rules.append("""
    .st-key-_ige_language_header [data-testid="stPopoverButton"] p::before {
        width: 1rem;
        height: .67rem;
        margin-inline-end: .23rem;
        vertical-align: -.07rem;
    }
    .st-key-_ige_i18n_choose_auto button p {
        white-space: normal;
        overflow-wrap: anywhere;
    }
    """)
    return "<style>\n" + "\n".join(rules) + "\n</style>"
