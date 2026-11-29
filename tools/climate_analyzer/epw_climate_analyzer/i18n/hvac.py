"""E7A: locale-only adapters for outdoor-air conditioning and economizer screens."""
from .translator import tr
from .explorer import option_label,calendar_label
from .scientific import hours,threshold
from .formatting import format_number
from .temperature_specific import mark_specific
from ..hvac_findings import LOAD_COLUMNS,conditioning_summary,conditioning_interpretation,economizer_stages,economizer_interpretation
LABELS={
  "HVAC operation and passive strategies": "heading",
  "Solar-shading screening requires usable global horizontal irradiation observations.": "no_ghi",
  "Humidity and enthalpy analyses are available under Humidity; heating and cooling degree metrics under Temperature. This page provides additional climate-based design screening.": "scope",
  "Analysis type": "analysis",
  "Passive strategy summary": "passive",
  "Economizer availability": "economizer",
  "Design-day candidates": "design",
  "Ventilation load proxy": "ventilation",
  "Adaptive comfort": "adaptive",
  "Threshold sensitivity": "sensitivity",
  "Temperature, humidity ratio and dry-air specific volume are required.": "required",
  "Outdoor airflow [m³/h]": "flow",
  "Heating target [°C]": "heat",
  "Cooling target [°C]": "cool",
  "Minimum humidity ratio [g/kg]": "low_w",
  "Maximum humidity ratio [g/kg]": "high_w",
  "Invalid airflow or target deadbands. Require nonnegative airflow, heating target at or below cooling target, and ordered nonnegative humidity limits.": "invalid",
  "The reference uses outdoor dry-air mass from specific volume, humidity-dependent sensible heat capacity and water-vapour phase-change energy at constant outdoor airflow.": "method",
  "This is a weather-based reference for outdoor-air treatment. Building heating/cooling demand, peak plant capacity, heat recovery, efficiency and energy consumption require a separate building and system model.": "boundary",
  "Monthly grouped energies": "grouped",
  "Monthly stacked contributions": "stacked",
  "Load duration curves": "duration",
  "Monthly outdoor-air sensible and latent energy": "load_month",
  "Outdoor-air load duration": "load_duration",
  "Reference conditioning energy [kWh]": "energy_axis",
  "Sensible heating": "sensible_heat",
  "Sensible cooling": "sensible_cool",
  "Latent humidification": "latent_humid",
  "Latent dehumidification": "latent_dehumid",
  "Valid hours": "valid_hours",
  "Selected hours": "selected_hours",
  "Sensible total": "sensible_total",
  "Latent total": "latent_total",
  "Combined conditioning indicator": "combined",
  "Latent share [%]": "latent_share",
  "Latent to sensible ratio": "latent_ratio",
  "Calculated energy summary": "summary",
  "No complete outdoor-air conditioning observations are available.": "load_empty",
  "Latent treatment is the larger reference contribution. Assess moisture control, recovery and coincident peak humidity.": "latent_dominates",
  "Sensible treatment is at least as large as latent treatment. Assess ventilation heat recovery, supply-air temperature and schedules.": "sensible_dominates",
  "Return-air enthalpy reference [kJ/kg]": "h_return",
  "Eligible hours by period": "eligible",
  "Climatic screening stages": "stages",
  "Economizer screening by climatic criterion": "economizer_title",
  "Air-side economizer availability": "availability_title",
  "Criterion": "criterion",
  "Coincident valid weather": "coincident",
  "Temperature range": "temp_range",
  "Temperature and enthalpy": "combined_criteria",
  "No coincident valid temperature and enthalpy observations are available.": "econ_empty"
}
def msg(key,locale,**values):return tr("hvac."+key,locale=locale,**values)
def shown(value,locale):
    return msg(LABELS[value],locale) if isinstance(value,str) and value in LABELS else option_label(value,locale)
def n(v,locale,d=1):return format_number(float(v),locale=locale,decimals=d,grouping=True)
def conditioning_note(df,q,locale,*,airflow,heat,cool,w_low,w_high):
    if locale=="en":return conditioning_interpretation(df,q,airflow=airflow,heat=heat,cool=cool,w_low=w_low,w_high=w_high)+" "+msg("boundary",locale)
    s=conditioning_summary(df,q)
    if not s["Valid hours"]:return msg("load_empty",locale)
    monthly=q[list(LOAD_COLUMNS)].resample("MS").sum(min_count=1)
    parts=[]
    for c in LOAD_COLUMNS:
        part=msg("component",locale,name=shown(c,locale),energy=n(s[c],locale,0))
        v=monthly[c].dropna()
        if s[c]>0 and len(v):part+=" ("+msg("peak",locale,month=calendar_label(v.idxmax().strftime("%B %Y"),locale))+")"
        parts.append(part)
    note=msg("load_note",locale,flow=n(airflow,locale,0),heat=threshold(heat,locale),cool=threshold(cool,locale),low=threshold(w_low,locale),high=threshold(w_high,locale),components="; ".join(parts),valid=hours(s["Valid hours"],locale),coverage=n(100*s["Valid hours"]/s["Selected hours"],locale),sensible=n(s["Sensible total"],locale,0),latent=n(s["Latent total"],locale,0),share=n(s["Latent share [%]"],locale))
    return note+" "+msg("latent_dominates" if s["Latent total"]>s["Sensible total"] else "sensible_dominates",locale)+" "+msg("boundary",locale)
def conditioning_display(fig,df,q,locale,*,duration=False,**params):
    names={c:shown(c,locale) for c in LOAD_COLUMNS}
    labels={c:shown(c,locale) for c in ("Month","Physical hours","Reference conditioning energy [kWh]")}
    return mark_specific(fig,locale=locale,title_key="hvac."+("load_duration" if duration else "load_month"),names=names,labels=labels),conditioning_note(df,q,locale,**params)
def economizer_note(df,locale,*,h_return=50.,t_min=5.,t_max=24.):
    s=economizer_stages(df,h_return=h_return,t_min=t_min,t_max=t_max)
    valid,thermal,eligible=s["Hours"].tolist()
    if not valid:return msg("econ_empty",locale)
    if locale=="en":return economizer_interpretation(df,h_return=h_return,t_min=t_min,t_max=t_max)
    return msg("econ_note",locale,low=threshold(t_min,locale),high=threshold(t_max,locale),reference=threshold(h_return,locale),valid=hours(valid,locale),thermal=hours(thermal,locale),eligible=hours(eligible,locale),share=n(100*eligible/valid,locale))
def economizer_display(fig,df,locale,*,stages=True,h_return=50.,t_min=5.,t_max=24.):
    if locale!="en" and stages:
        t=fig.data[0]
        fig.update_xaxes(tickmode="array",tickvals=list(t.x),ticktext=[shown(c,locale) for c in t.x])
    labels={c:shown(c,locale) for c in ("Criterion","Observed hours","Hours","Period","Month")}
    return mark_specific(fig,locale=locale,title_key="hvac."+("economizer_title" if stages else "availability_title"),labels=labels),economizer_note(df,locale,h_return=h_return,t_min=t_min,t_max=t_max)
def table_display(table,locale):
    out=table.rename(columns=lambda c:shown(c,locale),index=lambda c:shown(c,locale))
    if "Criterion" in table:
        out[shown("Criterion",locale)]=table["Criterion"].map(lambda c:shown(c,locale))
    return out
