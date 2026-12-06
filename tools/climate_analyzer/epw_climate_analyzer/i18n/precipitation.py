"""E5A display-only localization of precipitation totals and snow duration."""
from .translator import tr
from .explorer import option_label, calendar_label
from .scientific import hours, threshold
from .formatting import format_number
from .temperature_specific import mark_specific
from ..precipitation_findings import _valid, P, DURATION, SNOW
from ..precipitation import complete_daily_precipitation
from ..aggregations import native_interval_hours
from ..temporal_filtering import time_basis, CALENDAR_PROFILE

LABELS = {
    "Precipitation and snow": "heading",
    "Precipitation totals": "totals",
    "Annual precipitation indices": "annual",
    "Precipitation-day severity": "severity",
    "Liquid precipitation explorer": "rain_explorer",
    "Precipitation variable explorer": "variable_explorer",
    "Wet and dry spells": "spells",
    "Precipitation accumulation": "accumulation",
    "Empirical IDF": "idf",
    "Temperature–precipitation diagrams": "climate",
    "Wind-driven rain by façade sector": "wind_rain",
    "Precipitation-record occurrence": "records",
    "Measured precipitation duration": "duration",
    "Snow depth explorer": "snow_explorer",
    "Snow-cover duration": "snow_hours",
    "Snow-season indices": "snow_indices",
    "Snow-cover calendar": "snow_calendar",
    "Freeze–thaw days": "freeze",
    "The loaded climate interval does not contain usable liquid-precipitation or snow-depth observations.": "unavailable",
    "Analysis type": "analysis",
    "Liquid precipitation": "rain",
    "Snow cover": "snow",
    "Period totals": "period_totals",
    "Cumulative annual profile": "cumulative",
    "Representation": "representation",
    "Aggregation": "aggregation",
    "Period": "period",
    "Quantity": "quantity",
    "Observed snow-cover hours": "snow_axis",
    "No valid observations for this analysis.": "empty"
}
def msg(key, locale, **values):
    return tr("precip."+key, locale=locale, **values)

def label(value, locale):
    return msg(LABELS[value],locale) if value in LABELS else option_label(value,locale)

def n(value, locale, decimals=1):
    return format_number(float(value),locale=locale,decimals=decimals,grouping=True)

def rainfall_note(df, locale):
    v=_valid(df,P).dropna()
    if v.empty:return msg("empty",locale)
    note=msg("rain_note",locale,total=n(v.sum(),locale,2),count=hours(len(v),locale),
             positive=hours(v.gt(0).sum(),locale),peak=n(v.max(),locale,2))
    try:daily=complete_daily_precipitation(df).dropna()
    except ValueError:return note
    if not daily.empty:
        note+=" "+msg("daily_note",locale,days=hours(len(daily),locale),
            wet=hours(daily.ge(1).sum(),locale),heavy=hours(daily.ge(10).sum(),locale),
            very_heavy=hours(daily.ge(20).sum(),locale),peak=n(daily.max(),locale,2))
    return note

def duration_note(df,locale):
    v=_valid(df,DURATION).dropna()
    if v.empty:return msg("empty",locale)
    return msg("duration_note",locale,total=n(v.sum()/60,locale,2),count=hours(len(v),locale),
               positive=hours(v.gt(0).sum(),locale),peak=n(v.max(),locale,2))

def snow_note(df,locale):
    v=_valid(df,SNOW).dropna()
    if v.empty:return msg("empty",locale)
    dt=native_interval_hours(df); positive=int(v.gt(0).sum())
    return msg("snow_note",locale,low=n(v.min(),locale),high=n(v.max(),locale),
        hours=hours(positive*dt,locale),share=n(100*positive/len(v),locale),cadence=threshold(dt*60,locale))

def _range(x,locale):
    v=x.dropna()
    return dict(low=n(v.min(),locale,2),high=n(v.max(),locale,2),
        low_period=calendar_label(str(v.idxmin()),locale),high_period=calendar_label(str(v.idxmax()),locale))

def _basis(df,locale):
    return msg("calendar_basis" if time_basis(df)==CALENDAR_PROFILE else "observed_basis",locale)

def total_display(fig,df,column,period,x,locale):
    source,unit=("Liquid precipitation","mm") if column==P else ("Measured precipitation duration","h")
    quantity=label(source,locale)
    mark_specific(fig,locale=locale,title_key="precip.total_title",
        title_values={"quantity":quantity,"period":label(period,locale)},
        names={source:quantity},labels={"Period":msg("period",locale)})
    note=msg("total_range",locale,quantity=quantity,unit=unit,**_range(x,locale))
    return fig," ".join((note,_basis(df,locale),rainfall_note(df,locale) if column==P else duration_note(df,locale)))

def snow_hours_display(fig,df,x,locale):
    mark_specific(fig,locale=locale,title_key="precip.snow_hours",
        names={"Snow cover":msg("snow",locale)},labels={"Period":msg("period",locale),
        "Observed snow-cover hours":msg("snow_axis",locale)})
    return fig," ".join((msg("snow_range",locale,**_range(x,locale)),_basis(df,locale),snow_note(df,locale)))

def severity_display(fig,df,locale):
    mark_specific(fig,locale=locale,title_key="precip.severity_title",
        labels={"Month":option_label("Month",locale),"Complete days":msg("complete_days",locale)})
    return fig,rainfall_note(df,locale)
