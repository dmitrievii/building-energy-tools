"""E7C: localized adaptive-comfort findings and presentation only."""
import pandas as pd
from .translator import tr
from .explorer import option_label
from .formatting import format_number,format_date
from .temperature_specific import mark_specific

def msg(key,locale,**values):return tr("adaptive."+key,locale=locale,**values)
def shown(value,locale):
    from ..p3_adaptive_chart import STRICT_MODE,RESEARCH_MODE
    keys={STRICT_MODE:"strict",RESEARCH_MODE:"research"}
    return msg(keys[value],locale) if value in keys else option_label(value,locale)
def n(value,locale):return format_number(float(value),locale=locale,decimals=1,grouping=True)
def finding(table,locale,*,extrapolate=False):
    from ..p3_adaptive_chart import adaptive_statistics,adaptive_interpretation
    if locale=="en":
        return adaptive_interpretation(table,extrapolate=extrapolate)
    a=adaptive_statistics(table)
    parts=[msg("applicability",locale,valid=str(a["standard_days"]),selected=str(a["selected_days"]),share=n(100*a["standard_days"]/max(1,a["selected_days"]),locale),low=str(a["below_days"]),high=str(a["above_days"]),unknown=str(a["unknown_days"]))]
    if a["standard_days"]:
        parts.append(msg("neutral_range",locale,low=n(a["neutral_min"],locale),high=n(a["neutral_max"],locale)))
    parts.append(msg("bands_note",locale))
    parts.append(msg("scope",locale))
    if extrapolate:
        parts.append(msg("research_note",locale,count=str(a["research_days"]),selected=str(a["selected_days"]),share=n(100*a["research_days"]/max(1,a["selected_days"]),locale)))
        if a["research_days"]:
            parts.append(msg("research_range",locale,low=n(a["research_min"],locale),high=n(a["research_max"],locale)))
    return " ".join(parts)

def presentation(fig,table,locale,*,extrapolate=False):
    if locale=="en":return fig
    names={"Outdoor running mean":msg("running",locale),"Neutral operative temperature":msg("neutral",locale),"Neutral temperature · research extrapolation":msg("neutral_extra",locale)}
    for cat in ("I","II","III"):
        names["Category "+cat]=msg("category",locale,category=cat)
        names["Category "+cat+" · research extrapolation"]=msg("category_extra",locale,category=cat)
    dates=pd.date_range(table.index.min(),table.index.max(),freq="D")
    day_text=[format_date(d,locale=locale,include_year=True) for d in dates]
    # The canonical date strings and band limits in customdata remain intact.
    # Localized hover dates are presentation-only text, indexed by source date.
    for trace in fig.data:
        source=trace.name
        if source not in ("Outdoor running mean","Neutral operative temperature","Neutral temperature · research extrapolation"):continue
        trace.text=day_text
        hover=trace.hovertemplate
        if source=="Outdoor running mean":
            trace.hovertemplate=hover.replace("%{customdata}","%{text}").replace("Outdoor running mean:",msg("running",locale)+":")
        else:
            trace.hovertemplate=hover.replace("%{customdata[0]}","%{text}").replace("Neutral:",msg("neutral_hover",locale)+":").replace("Research extrapolation:",msg("extra_hover",locale)+":")
    labels={"Temperature [°C]":msg("temp_axis",locale),"Day of year":msg("day_axis",locale),"Date":option_label("Date",locale)}
    return mark_specific(fig,locale=locale,title_key="adaptive."+("title_research" if extrapolate else "title"),names=names,labels=labels)
