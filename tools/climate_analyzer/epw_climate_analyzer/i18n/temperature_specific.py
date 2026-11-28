"""D3 explicit labels for temperature-specific charts, applied after canonical reflow."""
from .translator import tr
from .explorer import PENDING,calendar_label
from .formatting import format_number

THRESHOLD_MODES = {
    "Below heating threshold":"temperature.threshold.below",
    "Above cooling threshold":"temperature.threshold.above",
    "Heating and cooling thresholds":"temperature.threshold.both",
    "Frost hours (Tdry < 0 °C)":"temperature.threshold.frost",
    "Nighttime hours > 20 °C (20:00–06:59)":"temperature.threshold.night",
}
GROUND_MODES = {
    "Monthly profiles vs depth":"ground.mode.profiles",
    "Animated monthly profile":"ground.mode.animated",
    "Looping GIF":"ground.mode.gif",
    "Temperature through year at selected depth":"ground.mode.depth",
    "Depth–time heatmap":"ground.mode.heatmap",
    "Measured shallow ground temperature":"ground.mode.measured",
    "Measured vs calculated":"ground.mode.compare",
}
EXTREME_MODES = {"Extreme events and day indicators":"temperature.extreme.events",
                 "Daily extremes and ranking":"temperature.extreme.ranking"}
GROUND_LABELS = {
    "Ground temperature [°C]":"ground.axis_temperature",
    "Depth below ground [m]":"ground.axis_depth",
    "Depth [m]":"ground.depth",
    "Observed [°C]":"ground.axis_observed",
    "Calculated [°C]":"ground.axis_calculated",
    "Sensor depth":"ground.sensor_depth",
    "Month":"explorer.month",
}
def option(value, mapping, locale):
    return tr(mapping[value],locale=locale)

def mark_specific(fig, *, locale, title_key, title_values=None, names=None, labels=None):
    if locale=="en":return fig
    meta=dict(fig.layout.meta or {})
    meta[PENDING]={"locale":locale,"canonical_title":str(fig.layout.title.text or ""),
        "title":tr(title_key,locale=locale,**(title_values or {})),"chart_type":"temperature_specific",
        "explicit_names":dict(names or {}),"explicit_labels":dict(labels or {})}
    meta["ige_i18n_interpretation_locale"]=locale
    fig.update_layout(meta=meta)
    return fig

def ground_figure(fig,locale,title_key,*,title_values=None):
    if locale=="en":return fig
    names={}
    for trace in fig.data:
        old=str(trace.name or "")
        if old.endswith(" observed"):
            names[old]=tr("ground.observed_month",locale=locale,month=calendar_label(old[:-9],locale))
        else:
            names[old]=calendar_label(old,locale)
    labels={k:tr(v,locale=locale) for k,v in GROUND_LABELS.items()}
    return mark_specific(fig,locale=locale,title_key=title_key,title_values=title_values,names=names,labels=labels)

def threshold_trace_label(value,locale):
    from .scientific import threshold
    if value=="Above 20 °C · 20:00–06:59":return tr("temperature.threshold.trace_night",locale=locale)
    prefix,number,_=value.split(" ")
    return tr("temperature.threshold.trace_below" if prefix=="Below" else "temperature.threshold.trace_above",
              locale=locale,value=threshold(float(number),locale))
