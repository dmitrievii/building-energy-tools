"""Unicode fonts for captured multilingual reports; no session-owned font state."""
import os
from pathlib import Path
from threading import RLock
import re

REGULAR = "IGEReportDejaVuSans"
BOLD = "IGEReportDejaVuSans-Bold"
_LOCK = RLock()
_CYRILLIC = re.compile(r"[\u0400-\u052f]")


def needs_unicode(items, title):
    # Captured locale is immutable snapshot metadata. Also handle Russian
    # user-authored text or older snapshots without capture-locale metadata.
    if _CYRILLIC.search(str(title)):
        return True
    for item in items:
        context = item.get("context", {})
        if context.get("capture locale", "en") != "en":
            return True
        if any(_CYRILLIC.search(str(item.get(key, ""))) for key in ("title", "interpretation", "note")):
            return True
        if _CYRILLIC.search(str(context)):
            return True
    return False


class FontResourceError(RuntimeError):
    """Required Unicode export font is unavailable."""


def _font_paths(*, require_bold=True):
    override = os.environ.get("IGE_REPORT_FONT_DIR")
    roots = ([Path(override)] if override else [
        Path("/usr/share/fonts/truetype/dejavu"),
        Path("/usr/share/fonts/truetype/dejavu-core"),
        Path("/usr/share/fonts/dejavu"),
        Path("/usr/share/fonts/TTF"),
        Path("/usr/share/fonts/dejavu-sans-fonts"),
        Path("/usr/local/share/fonts"),
    ])
    for root in roots:
        pair = root / "DejaVuSans.ttf", root / "DejaVuSans-Bold.ttf"
        if pair[0].is_file() and (not require_bold or pair[1].is_file()):
            return pair
    if not override:
        # Some distributions install fonts in nested directories.
        for root in (Path("/usr/share/fonts"), Path("/usr/local/share/fonts")):
            for regular in sorted(root.rglob("DejaVuSans.ttf")):
                bold = regular.with_name("DejaVuSans-Bold.ttf")
                if not require_bold or bold.is_file():
                    return regular, bold
    raise FontResourceError("Unicode export requires DejaVu Sans font resources. "
                       "Install fonts-dejavu-core or set IGE_REPORT_FONT_DIR; printable HTML remains available.")


def report_fonts(items, title):
    if not needs_unicode(items, title):
        return "Helvetica", "Helvetica-Bold"
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    with _LOCK:
        existing = set(pdfmetrics.getRegisteredFontNames())
        if not {REGULAR, BOLD}.issubset(existing):
            regular, bold = _font_paths()
            # Register complete Unicode cmap fonts once per worker. No
            # per-export user data are retained in this process-global registry.
            if REGULAR not in existing:
                pdfmetrics.registerFont(TTFont(REGULAR, str(regular)))
            if BOLD not in existing:
                pdfmetrics.registerFont(TTFont(BOLD, str(bold)))
            pdfmetrics.registerFontFamily(REGULAR, normal=REGULAR, bold=BOLD,
                                          italic=REGULAR, boldItalic=BOLD)
        return REGULAR, BOLD
