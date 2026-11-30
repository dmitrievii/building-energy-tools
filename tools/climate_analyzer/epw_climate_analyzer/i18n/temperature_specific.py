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
    from .chart_identity import freeze_chart_identity
    freeze_chart_identity(fig)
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
        elif old in ("Calculated profile","GeoSphere observed"):
            names[old]=tr("ground.calculated_profile" if old=="Calculated profile" else "ground.geosphere_observed",locale=locale)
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


def cumulative_degree_display(fig,df,summaries,locale,parameters):
    from .temperature import TRACE_KEYS,degree_values
    from ..temporal_filtering import time_basis,CALENDAR_PROFILE
    names={}
    for name,*_ in summaries:
        label,sep,year=name.partition(" · ")
        names[name]=tr(TRACE_KEYS[label],locale=locale)+sep+year
    low=min(summaries,key=lambda a:a[1]);high=max(summaries,key=lambda a:a[1])
    note=tr("temperature.cumulative.finding",locale=locale,
            low=format_number(low[1],locale=locale,decimals=2,grouping=True),
            high=format_number(high[1],locale=locale,decimals=2,grouping=True),
            low_name=names[low[0]],high_name=names[high[0]])
    if time_basis(df)==CALENDAR_PROFILE:note+=" "+tr("temperature.cumulative.calendar",locale=locale)
    note+=" "+tr("temperature.cumulative.detail",locale=locale)
    labels={"End of calendar month":tr("temperature.cumulative.axis_month",locale=locale),
            "Cumulative observed contribution [K·h]":tr("temperature.cumulative.axis_value",locale=locale)}
    for trace in fig.data:
        hover=trace.hovertemplate
        for old,key in (("Accumulated","hover_accumulated"),("Monthly contribution","hover_month"),("Calendar coverage","hover_coverage")):
            hover=hover.replace("<br>"+old+":","<br>"+tr("temperature.cumulative."+key,locale=locale)+":")
        trace.hovertemplate=hover
    return mark_specific(fig,locale=locale,title_key="temperature.cumulative.title",
        title_values=degree_values(*parameters,locale),names=names,labels=labels),note


EVENT_VIEWS={"Heatwaves, cold spells and consecutive days":"temperature.event.waves",
             "Frost days and tropical nights":"temperature.event.indicators"}
EVENT_STYLES={"Event timeline":"temperature.event.timeline",
              "Duration and intensity":"temperature.event.intensity",
              "Duration distribution":"temperature.event.distribution"}
def day_indicator_display(fig,locale):
    names={k:tr(v,locale=locale) for k,v in (
        ("Frost days (Tmin < 0 °C)","temperature.event.frost"),
        ("Tropical nights (daily Tmin ≥ 20 °C)","temperature.event.tropical"))}
    return mark_specific(fig,locale=locale,title_key="temperature.event.indicators",names=names,
        labels={"Complete days":tr("temperature.event.complete_days",locale=locale)})

def event_summary(table,locale):
    if table.empty:return tr("temperature.event.none",locale=locale)
    return tr("temperature.event.summary",locale=locale,count=format_number(len(table),locale=locale,decimals=0,grouping=True),
              duration=format_number(float(table.duration.max()),locale=locale,decimals=0))

def event_display(fig,table,style,quantity,threshold_value,above,locale):
    from .explorer import label
    from .scientific import threshold
    stat=quantity.split(" ")[1].capitalize()
    translated_quantity=tr("temperature.event.daily_quantity",locale=locale,stat=label(stat,locale))
    names={quantity:translated_quantity,
           f"Threshold: {threshold_value:g}":tr("temperature.event.trace_threshold",locale=locale,value=threshold(threshold_value,locale)),
           "Number of events":tr("temperature.event.count",locale=locale),
           "Zero excess":tr("temperature.event.zero",locale=locale),
           "Area = cumulative threshold excess":tr("temperature.event.area",locale=locale)}
    keys={"Event timeline":"timeline","Duration and intensity":"intensity","Duration distribution":"distribution"}
    note=event_summary(table,locale)+" "+tr("temperature.event.method",locale=locale)
    if style=="Duration and intensity":
        worst=table.loc[table.excess.idxmax()]
        extreme=table.loc[table.peak.idxmax() if above else table.peak.idxmin()]
        def n(value):return format_number(float(value),locale=locale,decimals=2,grouping=True)
        note+=" "+tr("temperature.event.bubble_note",locale=locale,severity=n(worst.excess),
            duration=format_number(float(worst.duration),locale=locale,decimals=0),
            start=worst.start.strftime("%d.%m.%Y"),peak=n(extreme.peak),
            peak_start=extreme.start.strftime("%d.%m.%Y"),stat=label("Maximum" if above else "Minimum",locale))
    return mark_specific(fig,locale=locale,title_key="temperature.event.title_"+keys[style],
        names=names,labels={quantity:translated_quantity,"Duration [days]":tr("temperature.event.duration",locale=locale),
        "Number of events":tr("temperature.event.count",locale=locale)}),note


def animated_ground_display(fig,locale):
    """Keep canonical frame names and animation arguments; translate display only."""
    if locale=="en" or not fig.frames:return fig
    first=calendar_label(fig.frames[0].name,locale)
    ground_figure(fig,locale,"ground.animation_title",title_values={"month":first})
    for menu in fig.layout.updatemenus:
        for button in menu.buttons:
            if button.label in ("Play","Pause"):button.label=tr("ground."+button.label.lower(),locale=locale)
    for slider in fig.layout.sliders:
        slider.currentvalue.prefix=tr("explorer.month",locale=locale)+": "
        for step in slider.steps:step.label=calendar_label(step.label,locale)
    return fig
