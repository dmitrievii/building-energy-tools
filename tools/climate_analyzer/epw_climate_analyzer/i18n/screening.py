"""E7E display-only adapters for threshold sensitivity and degree screening."""
import numpy as np
from .translator import tr
from .temperature_specific import mark_specific
from .scientific import number,threshold
from .humidity import surface_label
LABELS={
  "Passive design · neutral-temperature window": "neutral_title",
  "Economizer · temperature and enthalpy limits": "economizer_title",
  "Solar protection · climatic thresholds": "solar_title",
  "Heating threshold [°C]": "heat",
  "Cooling threshold [°C]": "cool",
  "Minimum outdoor temperature [°C]": "min_t",
  "Maximum outdoor temperature [°C]": "max_t",
  "Return-air enthalpy reference [kJ/kg dry air]": "enthalpy",
  "Minimum GHI intensity [W/m²]": "ghi",
  "Neutral-temperature": "neutral_result",
  "Eligible": "economizer_result",
  "Solar-protection": "solar_result",
  "Surface moisture-risk": "surface_result",
  "Active reference": "active",
  "Total qualifying": "total",
  "Change from reference": "change",
  "Compare heating and cooling thresholds to assess the duration within the outdoor neutral-temperature band.": "neutral_explain",
  "Compare maximum outdoor temperature and return-air enthalpy reference to assess outdoor-air cooling opportunities.": "economizer_explain",
  "Compare outdoor temperature and horizontal solar intensity required to trigger solar protection.": "solar_explain",
  "The neutral interval includes both temperature boundaries. It describes only the outdoor temperature band, not indoor comfort or building demand.": "neutral_rule",
  "Both thresholds are inclusive lower limits. Interval GHI energy is converted to mean horizontal irradiance using the declared cadence.": "solar_rule",
  "Grey cells indicate inadmissible threshold combinations.": "grey",
  "Positive values indicate more qualifying duration than the reference; negative values indicate less.": "relative",
  "Results quantify climate-screening opportunities or exposure. Actual building energy demand and system sizing require separate analysis.": "scope",
  "The selected source or threshold configuration is inadmissible. Check source coverage, axis ranges and the reference pair.": "invalid",
  "Degree metrics are temperature-time indicators (K·h or K·d), not energy in kWh. Building heating and cooling demand additionally depends on envelope, ventilation, gains, storage and operation.": "degree_boundary",
  "Indicator": "indicator"
}
def msg(key,locale,**values):return tr("screen."+key,locale=locale,**values)
def shown(value,locale):
    return msg(LABELS[value],locale) if isinstance(value,str) and value in LABELS else surface_label(value,locale)
def sensitivity_display(fig,kind,hours,denom,ref,ref_hours,relative,percentage,locale,fixed):
    from .chart_identity import freeze_chart_identity
    freeze_chart_identity(fig)
    from ..threshold_sensitivity import SPECS
    spec=SPECS[kind];unit="%" if percentage and not relative else "h"
    result=shown(spec.result,locale)
    text=[msg("base",locale,result=result,valid=number(denom,locale))]
    finite=hours[np.isfinite(hours)]
    if finite.size:text.append(msg("range",locale,low=number(finite.min(),locale),high=number(finite.max(),locale)))
    if np.isfinite(ref_hours):text.append(msg("ref",locale,x=threshold(ref[0],locale),y=threshold(ref[1],locale),hours=number(ref_hours,locale),share=number(100*ref_hours/denom,locale)))
    text.append(msg(kind+"_rule",locale,**({"low":threshold((fixed or {}).get("t_min_c",5.),locale)} if kind=="economizer" else {})))
    if np.isnan(hours).any():text.append(msg("grey",locale))
    if relative:text.append(msg("relative",locale))
    text.append(msg("scope",locale))
    if locale!="en":
        fig=mark_specific(fig,locale=locale,title_key="screen."+kind+"_title",
            names={"Active reference":msg("active",locale)},labels={spec.x_label:shown(spec.x_label,locale),spec.y_label:shown(spec.y_label,locale)})
    return display_heatmap(fig,kind,locale,relative,percentage)," ".join(text)
def display_heatmap(fig,kind,locale,relative,percentage):
    """Preserve canonical heatmap data and print metadata; only labels change."""
    from .chart_identity import freeze_chart_identity
    freeze_chart_identity(fig)
    if locale=="en":return fig
    from ..threshold_sensitivity import SPECS
    spec=SPECS[kind];unit="%" if percentage and not relative else "h"
    result=msg("change",locale) if relative else shown(spec.result,locale)
    t=fig.data[0]
    t.colorbar.title.text=result+" ["+unit+"]"
    t.hovertemplate=shown(spec.x_label,locale)+": %{x:.2f}<br>"+shown(spec.y_label,locale)+": %{y:.2f}<br>"+result+": %{z:,.2f} "+unit+"<br>"+msg("total",locale)+": %{customdata:,.1f} h<extra></extra>"
    for trace in fig.data[1:]:
        if trace.name=="Active reference":trace.hovertemplate=msg("active",locale)+"<extra></extra>"
    return fig
