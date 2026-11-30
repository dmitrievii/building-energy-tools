"""E7B: shared passive strategy ledger presentation; never translate data keys."""
import numpy as np
from .translator import tr
from .explorer import option_label,calendar_label
from .scientific import hours
from .formatting import format_number
from .temperature_specific import mark_specific
from ..aggregations import native_interval_hours
from ..temporal_filtering import time_basis,CALENDAR_PROFILE
LABELS={
  "View": "view",
  "Annual totals": "annual",
  "Monthly strategy matrix": "monthly",
  "Annual summary": "annual_summary",
  "By year": "by_year",
  "Selected-period summary": "pooled",
  "By year separates the selected records by actual source year. The selected-period summary pools only the current selection; neither view estimates missing intervals.": "year_note",
  "Strategy": "strategy",
  "Strategy screening criterion": "criterion",
  "Comfort without conditioning": "comfort_long",
  "Comfort": "comfort",
  "Natural ventilation": "nv",
  "Night flushing": "night",
  "Air-side economizer": "econ_long",
  "Economizer": "econ",
  "Dehumidification likely useful": "dehum_long",
  "Dehumidification": "dehum",
  "Humidification likely useful": "humid_long",
  "Humidification": "humid",
  "Heating likely required": "heat_long",
  "Heating": "heat",
  "Cooling likely required": "cool_long",
  "Cooling": "cool",
  "Solar shading likely useful": "shade_long",
  "Shading": "shade",
  "Eligible hours [h]": "hours",
  "Valid hours [h]": "valid",
  "Known unsuitable hours [h]": "unsuitable",
  "Unknown hours [h]": "unknown",
  "Selected source-record hours [h]": "selected",
  "Eligible share of valid hours [%]": "share",
  "Valid share of selected records [%]": "coverage",
  "Passive and HVAC strategy hours — selected period": "annual_title",
  "Passive and HVAC strategy hours by year": "year_title",
  "Monthly passive and HVAC strategy screens": "matrix_title",
  "Each cell shows independently screened eligible duration. White denotes an observed zero, grey denotes no admissible observations. Coverage is available in hover and tables.": "matrix_note",
  "Calendar-profile cells are mean observed duration contributions per selected source year-month; coverage includes unknown records. No missing duration is estimated.": "profile_note",
  "No source-supported passive strategies are available.": "no_data",
  "Strategy duration and coverage": "coverage_details",
  "Only strategies whose required source columns exist are shown. Unknown values do not qualify; absent timestamps contribute no duration.": "scope_note",
  "Thresholds: heating below 18 °C; cooling above 26 °C; comfort 20–26 °C and humidity ratio at most 12 g/kg; natural ventilation 16–26 °C and at most 9 g/kg; humidification below 3 g/kg; dehumidification above 10 g/kg; economizer 5–24 °C and enthalpy below 50 kJ/kg; shading at least 24 °C and 250 W/m² mean horizontal irradiance. Night flushing requires the complete reference-day maximum at least 26 °C and night temperature at most 20 °C (22:00–06:59).": "rules",
  "strategy": "strategy",
  "hours": "hours",
  "valid_hours": "valid",
  "unsuitable_hours": "unsuitable",
  "unknown_hours": "unknown",
  "selected_hours": "selected",
  "share_pct": "share",
  "coverage_pct": "coverage"
}
def msg(key,locale,**values):return tr("passive."+key,locale=locale,**values)
def shown(value,locale):
    return msg(LABELS[value],locale) if isinstance(value,str) and value in LABELS else option_label(value,locale)
def table_display(table,locale):
    out=table.copy()
    if "strategy" in out:out["strategy"]=out["strategy"].map(lambda v:shown(v,locale))
    return out.rename(columns=lambda c:shown("Year" if c=="year" else c,locale),index=lambda x:calendar_label(x,locale))
def note(df,table,locale,*,monthly=False,by_year=False):
    if table.empty:return msg("no_data",locale)
    text=[msg("base_note",locale,selected=hours(len(df)*native_interval_hours(df),locale))]
    # Year partitions are described individually, not misrepresented as
    # one combined year or a mutually exclusive allocation of hours.
    for year,part in table.groupby("year",sort=True) if by_year else [(None,table)]:
        if year is not None:text.append(shown("Year",locale)+" "+str(year)+":")
        for _,r in part.iterrows():
            strategy=shown(r.strategy,locale);unknown=hours(r.unknown_hours,locale)
            if not r.valid_hours:text.append(msg("item_unknown",locale,strategy=strategy,unknown=unknown))
            else:text.append(msg("item",locale,strategy=strategy,eligible=hours(r.hours,locale),valid=hours(r.valid_hours,locale),unknown=unknown,share=format_number(float(r.share_pct),locale=locale,decimals=1,grouping=True)))
    if monthly:
        text.append(msg("matrix_note",locale))
        if time_basis(df)==CALENDAR_PROFILE:text.append(msg("profile_note",locale))
    text.append(msg("scope_note",locale))
    return " ".join(text)
def presentation(fig,locale,*,monthly=False,by_year=False):
    from .chart_identity import freeze_chart_identity
    freeze_chart_identity(fig)
    key="matrix_title" if monthly else "year_title" if by_year else "annual_title"
    # Localized tick labels, never mutate category coordinates.
    axis=fig.layout.yaxis
    raw=list(dict.fromkeys(str(v) for t in fig.data for v in (t.y if t.y is not None else ())))
    if raw:fig.update_yaxes(tickmode="array",tickvals=raw,ticktext=[shown(v,locale) for v in raw])
    if monthly:
        rawx=list(fig.data[0].x)
        fig.update_xaxes(tickmode="array",tickvals=rawx,ticktext=[calendar_label(v,locale) for v in rawx])
        fig.data[0].colorbar.title.text=msg("hours",locale)
        fig.data[0].hovertemplate=("%{y}<br>"+shown("Month",locale)+": %{x}<br>"+msg("hours",locale)+": %{z:,.1f}<br>"+msg("valid",locale)+": %{customdata[0]:,.1f}<br>"+msg("selected",locale)+": %{customdata[1]:,.1f}<br>"+msg("coverage",locale)+": %{customdata[2]:.1f}<extra></extra>")
        if len(fig.data)>1:fig.data[1].hovertemplate="%{y}<br>"+msg("unknown",locale)+": %{customdata:,.1f}<extra></extra>"
    else:
        for t in fig.data:
            t.hovertemplate=("%{y}<br>"+msg("hours",locale)+": %{x:,.1f}<br>"+msg("valid",locale)+": %{customdata[0]:,.1f}<br>"+msg("unknown",locale)+": %{customdata[1]:,.1f}<br>"+msg("share",locale)+": %{customdata[2]:.1f}<br>"+msg("coverage",locale)+": %{customdata[3]:.1f}<extra></extra>")
    labels={"Hours":msg("hours",locale),"Strategy":msg("strategy",locale),"Strategy screening criterion":msg("criterion",locale),"Month":shown("Month",locale),"Year":shown("Year",locale)}
    return mark_specific(fig,locale=locale,title_key="passive."+key,labels=labels)
