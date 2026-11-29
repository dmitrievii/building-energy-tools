"""E5B: scientific presentation of already calculated precipitation events."""
import numpy as np
from .precipitation import msg,n,label,rainfall_note
from .scientific import hours,threshold
from .formatting import format_date,format_datetime
from .translator import tr
from .explorer import calendar_label,option_label
from .temperature_specific import mark_specific
from .solar_final import hover

LABELS={
  "Wet-day threshold [mm/day]": "wet_threshold",
  "Wet spells": "wet_spells",
  "Dry spells": "dry_spells",
  "Accumulation type": "accum_type",
  "Rolling precipitation totals": "rolling",
  "Cumulative observed blocks": "blocks",
  "Duration [h]": "duration_h",
  "Precipitation [mm]": "rain_axis",
  "Daily precipitation [mm]": "daily_axis",
  "Timestamp": "timestamp",
  "No complete accumulation windows in the selection.": "rolling_empty",
  "Accumulation restarts after missing values or gaps in source cadence. Each block contains only observed liquid precipitation.": "block_note",
  "Persistent wet spells inform moisture-safe façade details, drainage and drying-time assumptions.": "wet_design",
  "Dry spells inform rainwater storage drawdown and seasonal irrigation requirements.": "dry_design",
  "Integrated excess": "departure",
  "Start": "start",
  "Last observation": "last",
  "Duration": "duration_label",
  "Empirical rainfall intensity–duration–frequency": "idf_title",
  "Empirical return period [years]": "idf_return",
  "Intensity [mm/h]": "idf_intensity",
  "Requires native measured historical precipitation with a declared cadence of 60 minutes or finer, not EPW/generated data.": "idf_source",
  "No durations match the native cadence.": "idf_empty",
  "Rank": "rank",
  "Complete years": "complete_years",
  "Return period [years]": "idf_short_return",
  "The selected event analysis requires valid, ordered observations at a compatible cadence. Check source coverage and selected parameters.": "event_error"
}
def shown(value,locale):
    if value in LABELS:return msg(LABELS[value],locale)
    if value in ("Event type","Minimum consecutive days"):
        return tr("temperature.event."+("type" if value=="Event type" else "minimum"),locale=locale)
    return label(value,locale)

def annual_display(fig,column,locale):
    q=label("Liquid precipitation" if column=="liquid_precipitation_depth_mm" else "Measured precipitation duration",locale)
    unit="mm" if column=="liquid_precipitation_depth_mm" else "h"
    names={};values=[]
    for t in fig.data:
        old=str(t.name);suffix=old.partition(" · ")[2]
        name=q+(" · "+suffix if suffix else "")
        names[old]=name
        y=np.asarray(t.y,dtype=float);v=y[np.isfinite(y)]
        if len(v):values.append((float(v[-1]),name))
        t.hovertext=[calendar_label(str(x),locale) for x in t.x]
        if t.hovertemplate:t.hovertemplate=t.hovertemplate.replace("%{x}","%{hovertext}")
    hover(fig,{k:tr("solar.final."+v,locale=locale) for k,v in (
        ("Accumulated","accumulated"),("Monthly contribution","monthly_contribution"),("Calendar coverage","coverage"))})
    x=list(fig.data[0].x)
    fig.update_xaxes(tickmode="array",tickvals=x,ticktext=[calendar_label(str(v),locale) for v in x])
    lo=min(values,key=lambda r:r[0]);hi=max(values,key=lambda r:r[0])
    mark_specific(fig,locale=locale,title_key="precip.cumulative_title",title_values={"quantity":q},
        names=names,labels={"End of calendar month":tr("solar.final.end_month",locale=locale),
        f"Cumulative observed contribution [{unit}]":msg("cumulative_axis",locale,unit=unit)})
    return fig,msg("cumulative_note",locale,low=n(lo[0],locale,2),high=n(hi[0],locale,2),
        low_name=lo[1],high_name=hi[1],unit=unit)

def accumulation_display(fig,df,series,locale,*,window=None):
    if window is None:
        key="blocks";note=msg("block_note",locale)+" "+rainfall_note(df,locale)
    else:
        key="rolling";v=series.dropna()
        note=msg("rolling_empty",locale) if v.empty else msg("rolling_note",locale,
            window=threshold(window,locale),peak=n(v.max(),locale,2),
            date=format_datetime(v.idxmax(),locale=locale,include_year=True))
    mark_specific(fig,locale=locale,title_key="precip."+key,
        labels={"Precipitation [mm]":msg("rain_axis",locale),"Timestamp":msg("timestamp",locale),
                "Period":msg("timestamp",locale)})
    return fig,note

def spell_display(fig,table,style,wet,limit,minimum,locale):
    style={"timeline":"Event timeline","intensity":"Duration and intensity","distribution":"Duration distribution","duration":"Duration distribution"}.get(style,style)
    kind=msg("wet_spells" if wet else "dry_spells",locale)
    note=msg("spell_rule",locale,threshold=threshold(limit,locale),minimum=hours(minimum,locale))
    if table.empty:note+=" "+msg("spell_empty",locale,kind=kind)
    else:
        longest=table.loc[table.duration.idxmax()]
        note+=" "+msg("spell_note",locale,kind=kind,count=hours(len(table),locale),total=hours(table.duration.sum(),locale),
            longest=hours(longest.duration,locale),start=format_date(longest.start,locale=locale),
            end=format_date(longest.end,locale=locale))
    if style=="Duration and intensity" and not table.empty:
        worst=table.loc[table.excess.idxmax()];peak=table.loc[table.peak.idxmax() if wet else table.peak.idxmin()]
        note+=" "+msg("bubble_note",locale,severity=n(worst.excess,locale,2),start=format_date(worst.start,locale=locale),
            duration=hours(worst.duration,locale),peak=n(peak.peak,locale,2),peak_start=format_date(peak.start,locale=locale))
    note+=" "+msg("wet_design" if wet else "dry_design",locale)
    title={"Event timeline":"title_timeline","Duration and intensity":"title_intensity",
           "Duration distribution":"title_distribution"}[style]
    e=lambda k,**kw:tr("temperature.event."+k,locale=locale,**kw)
    names={"Daily precipitation [mm]":msg("daily_axis",locale),"Number of events":e("count"),
           f"Threshold: {limit:g}":e("trace_threshold",value=threshold(limit,locale)),
           "Zero excess":e("zero"),"Area = cumulative threshold excess":e("area")}
    labels={"Daily precipitation [mm]":msg("daily_axis",locale),"Duration [days]":e("duration"),
            "Number of events":e("count"),"Events":e("count"),"Date":tr("explorer.date",locale=locale)}
    hover(fig,{"Start":msg("start",locale),"Last observation":msg("last",locale),
               "Duration":msg("duration_label",locale),"Integrated excess":msg("departure",locale),
               **{k:option_label(k,locale) for k in ("Maximum","Minimum","Mean")}})
    for t in fig.data:
        if t.hovertemplate:t.hovertemplate=t.hovertemplate.replace("%{x:g} days","%{x:g} "+tr("explorer.days",locale=locale).lower())
    mark_specific(fig,locale=locale,title_key="temperature.event."+title,names=names,labels=labels)
    return fig,note

def idf_display(fig,table,locale):
    peak=table.loc[table.intensity_mm_h.idxmax()]
    mark_specific(fig,locale=locale,title_key="precip.idf_title",
        labels={"Empirical return period [years]":msg("idf_return",locale),"Intensity [mm/h]":msg("idf_intensity",locale)},
        names={str(t.name):str(t.name).replace(".",",") for t in fig.data} if locale!="en" else {})
    for t in fig.data:
        t.hovertemplate=(msg("idf_short_return",locale)+": %{x:.2f}<br>"+msg("idf_intensity",locale)+
                         ": %{y:.2f}<br>"+tr("explorer.year",locale=locale)+": %{customdata}<extra></extra>")
    return fig,msg("idf_note",locale,years=hours(table.year.nunique(),locale),
        peak=n(peak.intensity_mm_h,locale),duration=threshold(peak.duration_h,locale))

def idf_columns(locale):
    return {"duration_h":msg("duration_h",locale),"year":tr("explorer.year",locale=locale),
            "intensity_mm_h":msg("idf_intensity",locale),"rank":msg("rank",locale),
            "return_period_y":msg("idf_return",locale),"complete_years":msg("complete_years",locale)}
