"""E5D shared display-only precipitation, freeze and climate adapters."""
import numpy as np
from .precipitation import msg,n,label
from .scientific import hours,threshold
from .explorer import option_label,calendar_label
from .temperature_specific import mark_specific
from .translator import tr
from .solar_final import hover

FREEZE={"Daily crossing indicators":"crossings","Observed freeze–thaw sequences":"cycles",
        "Precipitation threshold [mm]":"freeze_threshold","Air freeze–thaw exposure days":"freeze_days_title",
        "Air freeze–thaw days":"freeze_days_trace","Wet freeze–thaw days":"wet_freeze",
        "Observed air freeze–thaw sequences":"freeze_cycles_title","Sequences":"sequence_count",
        "Observed complete sequences":"complete_sequences","Antecedent wet sequences":"wet_sequences",
        "Freeze timestamp":"freeze_time","Thaw timestamp":"thaw_time","Freeze-to-thaw duration [h]":"freeze_span",
        "Minimum air temperature [°C]":"min_air","Antecedent wet at freeze":"antecedent"}
CLIMATE={"Walter–Lieth diagram":"walter","Walter–Lieth":"walter","Climograph":"climograph",
         "Temperature–precipitation loop":"climate_loop","Temperature":"temperature","Temperature [°C]":"temperature_axis",
         "Mean temperature [°C]":"mean_temp","Precipitation":"precip_name","Precipitation [mm]":"rain_axis",
         "Monthly precipitation [mm]":"precip_axis","Monthly climate":"monthly_climate","Dry":"dry","Humid":"humid"}
def shown(value,locale):
    key=(FREEZE|CLIMATE).get(value)
    return msg(key,locale) if key else label(value,locale)
def event_columns(locale):
    return {c:msg(k,locale) for c,k in (("start","start"),("end","event_end"),("duration","event_duration"),
        ("peak","event_peak"),("mean","event_mean"),("excess","event_excess"))}
def freeze_columns(table,locale):
    return {c:shown(c,locale) for c in table.columns}
def freeze_display(fig,table,locale,*,cycles=False,limit=1.):
    if cycles:
        note=msg("freeze_none",locale) if table.empty else msg("freeze_cycle_note",locale,count=hours(len(table),locale),
            span=n(table["Freeze-to-thaw duration [h]"].max(),locale),limit=threshold(limit,locale))
    else:
        crossing=table.iloc[:,0].dropna()
        note=msg("empty",locale) if crossing.empty else msg("freeze_days_note",locale,cross=hours(crossing.sum(),locale),valid=hours(len(crossing),locale))
        if table.shape[1]>1:
            wet=table.iloc[:,1].dropna()
            if len(wet):note+=" "+msg("freeze_wet_note",locale,valid=hours(len(wet),locale),wet=hours(wet.sum(),locale),limit=threshold(limit,locale))
    names={k:shown(k,locale) for k in FREEZE}
    axes={"Period":msg("period",locale),"Complete days":msg("complete_days",locale),"Sequences":msg("sequence_count",locale),"days":msg("complete_days",locale)}
    mark_specific(fig,locale=locale,title_key="precip."+("freeze_cycles_title" if cycles else "freeze_days_title"),names=names,labels=axes)
    return fig,note+" "+msg("freeze_design",locale)
def calendar_display(fig,year,locale):
    z=np.asarray(fig.data[0].z,dtype=float);missing=np.asarray(fig.data[1].z,dtype=float)
    cover=int((z==1).sum());free=int((z==0).sum());unknown=int(np.isfinite(missing).sum())
    y=list(fig.data[0].y)
    fig.update_yaxes(tickmode="array",tickvals=y,ticktext=[msg(k,locale) for k in ("mon","tue","wed","thu","fri","sat","sun")])
    fig.data[0].hovertemplate="%{customdata}<br>"+msg("snow",locale)+": %{z}<extra></extra>"
    fig.data[1].hovertemplate="%{customdata}<br>"+msg("unknown",locale)+"<extra></extra>"
    mark_specific(fig,locale=locale,title_key="precip.snow_calendar",labels={"Calendar week position":msg("calendar_week",locale)})
    return fig,msg("snow_calendar_note",locale,year=str(year),cover=hours(cover,locale),free=hours(free,locale),unknown=hours(unknown,locale))
def climate_display(fig,table,style,locale):
    from ..extended_visualization import T,P
    observed=table[[T,P]].dropna()
    if observed.empty:return fig,msg("paired_empty",locale)
    month=lambda i:tr(f"calendar.month_{int(i)}_long",locale=locale)
    cold=observed[T].idxmin();warm=observed[T].idxmax();dry=observed[P].idxmin();wet=observed[P].idxmax()
    arid=observed.loc[observed[P]<2*observed[T]]
    parts=[msg("climate_range",locale,cold=n(observed.loc[cold,T],locale),cold_month=month(cold),warm=n(observed.loc[warm,T],locale),warm_month=month(warm),
        span=n(observed[T].max()-observed[T].min(),locale),dry=n(observed.loc[dry,P],locale),dry_month=month(dry),wet=n(observed.loc[wet,P],locale),wet_month=month(wet))]
    if len(observed)==12:parts.append(msg("climate_total",locale,total=n(observed[P].sum(),locale,0)))
    else:parts.append(msg("climate_coverage",locale,count=hours(len(observed),locale),months=", ".join(month(i) for i in range(1,13) if i not in observed.index)))
    if len(arid):parts.append(msg("arid_months",locale,months=", ".join(month(i) for i in arid.index),count=hours(len(arid),locale),valid=hours(len(observed),locale)))
    else:parts.append(msg("humid_months",locale,valid=hours(len(observed),locale)))
    if observed[T].min()<0:parts.append(msg("climate_frost",locale))
    if observed[T].max()>=20:parts.append(msg("climate_warm",locale))
    parts.append(msg("climate_warm_dry" if observed.loc[warm,P]<observed[P].median() else "climate_warm_wet",locale))
    parts.append(msg("paired_rule",locale))
    names={k:shown(k,locale) for k in CLIMATE}
    axes=names|{"Month":option_label("Month",locale)}
    if style=="Temperature–precipitation loop":
        for t in fig.data:
            if t.text is not None:t.text=[calendar_label(str(v),locale) for v in t.text]
    else:
        from ..extended_visualization import MONTHS
        fig.update_xaxes(tickmode="array",tickvals=list(MONTHS),ticktext=[calendar_label(v,locale) for v in MONTHS])
    mark_specific(fig,locale=locale,title_key="precip."+CLIMATE[style],names=names,labels=axes)
    return fig," ".join(parts)

def idf_error(exc,locale):
    """Classify existing kernel errors without changing scientific admission."""
    import re
    value=str(exc)
    match=re.fullmatch(r"Only (\d+) complete calendar years; at least 10 required\.",value)
    if match:return msg("idf_years",locale,years=hours(int(match.group(1)),locale))
    if value.startswith(("IDF requires provider-native measured historical precipitation","IDF requires a declared native cadence")):
        return msg("idf_source",locale)
    return value if locale=="en" else msg("event_error",locale)
