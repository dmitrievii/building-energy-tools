"""E8A geometry presentation and structured scientific messages."""
from .translator import tr
from .formatting import format_number,format_datetime
from .explorer import calendar_label

def msg(key,locale="en",**values):
    return tr("shading.geometry."+key,locale=locale,**values)

LABELS={
  "Shading analysis": "heading",
  "Irradiation reduction": "irradiation",
  "Façade orientation comparison": "orientation",
  "Geometry sensitivity": "sensitivity",
  "Seasonal and hourly shading": "temporal",
  "Geometric shading mask": "mask",
  "Climatic threshold sensitivity": "climatic",
  "Façade azimuth [°]": "az",
  "Window width [m]": "width",
  "Window height [m]": "height",
  "Overhang depth [m]": "overhang_depth",
  "Left fin depth [m]": "left_depth",
  "Right fin depth [m]": "right_depth",
  "Geometry view": "view",
  "Interactive 3D": "interactive",
  "Plan and elevation": "plan",
  "Window and shading geometry · interactive 3D": "title3d",
  "Window and shading geometry": "title2d",
  "Elevation · looking out": "elevation",
  "Plan · viewed from above": "plan_title",
  "Façade": "facade",
  "Window": "window",
  "Overhang": "overhang",
  "Left fin": "left",
  "Right fin": "right",
  "INDOORS": "indoors",
  "OUTDOORS": "outdoors",
  "Construction guide": "guide",
  "Façade plane": "plane",
  "Window opening": "opening",
  "Overhang edge": "overhang_edge",
  "Left fin edge": "left_edge",
  "Right fin edge": "right_edge",
  "Overhang projection": "projection",
  "Open aperture": "open",
  "Performance period": "period",
  "Selected period": "selected",
  "Hot conditions": "hot",
  "Cold conditions": "cold",
  "Outdoor temperature threshold [°C]": "temp_threshold",
  "No observations in this performance period.": "no_period",
  "Geometry ranges": "ranges",
  "Maximum overhang depth [m]": "max_overhang",
  "Maximum depth of each fin [m]": "max_fin",
  "Grid resolution per axis": "resolution",
  "Candidate overhang [m]": "cand_overhang",
  "Candidate depth of each fin [m]": "cand_fin",
  "Performance quantity": "quantity",
  "Remaining total irradiation": "remaining",
  "Intercepted direct irradiation": "intercepted",
  "Total irradiation reduction": "total_percent",
  "Direct irradiation reduction": "direct_percent",
  "Depth of each side fin [m]": "each_fin",
  "Active reference": "active",
  "Selected candidate": "candidate",
  "Current geometry": "current",
  "No shading": "no_shading",
  "Selected candidate · geometry": "candidate_geometry",
  "Candidate geometry view": "candidate_view",
  "Architectural comparison": "comparison",
  "No front-facing sun positions in this period.": "no_sun",
  "Solar position · date": "date",
  "Solar position · time": "time",
  "Projected direction of direct sun": "sun_direction",
  "Unavailable": "unavailable",
  "The blue diamond identifies the selected candidate.": "diamond"
}

def shown(value,locale="en"):
    if value in LABELS:return msg(LABELS[value],locale)
    if value in ("Winter","Spring","Summer","Autumn"):return calendar_label(value,locale)
    return value

def n(value,locale,decimals=1,grouping=False):
    import math
    return format_number(float(value),locale=locale,decimals=decimals,grouping=grouping) if math.isfinite(float(value)) else msg("unavailable",locale)

def quantity_label(value,locale):
    unit="%" if value.endswith("percent") else "kWh/m²"
    return msg(value,locale)+" ["+unit+"]"

def mark(fig,locale):
    meta=dict(fig.layout.meta or {})
    meta["ige_i18n_interpretation_locale"]=locale
    meta["ige_i18n_capture_locale"]=locale
    fig.update_layout(meta=meta)
    return fig

def comparison_note(stamp,scope,locale):
    return msg("comparison_note",locale,stamp=format_datetime(stamp,locale=locale,include_year=True),scope=shown(scope,locale))
