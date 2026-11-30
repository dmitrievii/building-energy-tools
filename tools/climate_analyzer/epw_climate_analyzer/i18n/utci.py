"""E6: display-only UTCI localization on admitted states and canonical stress bins."""
import numpy as np
from .translator import tr
from .explorer import option_label,calendar_label
from .scientific import hours,threshold
from .formatting import format_number
from .temperature_specific import mark_specific
from ..p3_comfort import CLASSES
from ..utci_presentation import RANGES
from ..utci_findings import exposure_statistics,paired_exposure_statistics,THRESHOLD_NAMES,utci_view_interpretation,utci_sensitivity_interpretation
LABELS={
  "Outdoor thermal comfort · UTCI": "heading",
  "Coincident temperature, humidity and wind are required.": "required",
  "Analysis year": "year",
  "All selected years": "all_years",
  "Radiation model": "model",
  "Uniform radiant offset": "uniform",
  "Open-sky screening": "open_sky",
  "Open sun": "sun",
  "Direct-beam shade": "shade",
  "UTCI combines air temperature, humidity, 10 m wind speed and human-equivalent mean radiant temperature (MRT). The model defines the radiant exposure scenario.": "definition",
  "Wind conversion factor to 10 m": "wind_factor",
  "Factor 1 assumes source wind at 10 m. Out-of-domain states remain missing.": "wind_note",
  "Mean radiant temperature minus air temperature [K]": "offset",
  "The selected difference defines the equivalent radiant environment throughout the selected period.": "offset_note",
  "Ground reflectance": "albedo",
  "Beam projected-area factor": "projected",
  "Ground minus air temperature [K]": "ground_delta",
  "Spherical-equivalent MRT uses measured sky longwave, ground emission at the specified temperature, absorptivity 0.70 and emissivity 0.95. Beam shade removes direct solar radiation while retaining sky and ground exchange.": "radiation_note",
  "Analysis type": "analysis",
  "UTCI heat map": "heatmap",
  "Monthly thermal-stress distribution": "stress",
  "UTCI duration curve": "duration",
  "Sun versus shade": "pair",
  "Sensitivity analysis": "sensitivity",
  "Reference air temperature [°C]": "ref_t",
  "Reference relative humidity [%]": "ref_rh",
  "Reference 10 m wind [m/s]": "ref_v",
  "Sensitivity axes": "sens_axes",
  "Air temperature × radiant offset": "t_offset",
  "Wind speed × radiant offset": "v_offset",
  "Air temperature × wind speed": "t_v",
  "Reference radiant offset [K]": "ref_offset",
  "UTCI dependency unavailable.": "dependency",
  "No admitted UTCI states.": "empty",
  "Exposure": "exposure",
  "All exposures": "all_exposures",
  "No common admitted exposure intervals.": "no_pair",
  "Comparison view": "comparison",
  "Monthly mean UTCI": "monthly_pair",
  "Monthly UTCI reduction": "monthly_delta",
  "Heat-stress exposure": "pair_stress",
  "Duration curves": "pair_duration",
  "Mean radiant temperature": "mrt",
  "Prepare UTCI and MRT CSV": "prepare_csv",
  "UTCI and MRT data · CSV": "csv",
  "Release CSV": "release_csv",
  "Extreme cold": "class_0",
  "Very strong cold": "class_1",
  "Strong cold": "class_2",
  "Moderate cold": "class_3",
  "Slight cold": "class_4",
  "No thermal stress": "class_5",
  "Moderate heat": "class_6",
  "Strong heat": "class_7",
  "Very strong heat": "class_8",
  "Extreme heat": "class_9",
  "UTCI stress [°C]": "stress_axis",
  "Air temperature [°C]": "t_axis",
  "10 m wind [m/s]": "v_axis",
  "Radiant offset [K]": "offset_axis",
  "Equivalent MRT [°C]": "mrt_axis",
  "Open sun minus shade [K]": "delta_axis",
  "Mean UTCI reduction": "mean_delta",
  "95th-percentile hourly reduction": "p95_delta",
  "UTCI threshold": "threshold",
  "Above 26 °C · heat stress": "threshold_26",
  "Above 32 °C · strong or greater": "threshold_32",
  "Above 38 °C · very strong or greater": "threshold_38",
  "Duration [h]": "duration_axis",
  "Paired hours": "paired_hours",
  "Fixed upper-inclusive UTCI boundaries: −40, −27, −13, 0, 9, 26, 32, 38 and 46 °C. The legend uses ten categorical colours and open-ended extremes. Exact UTCI remains in hover/data; missing or out-of-domain states remain uncoloured. The 9–26 °C category denotes no thermal stress (above 9 to 26 inclusive).": "stress_note",
  "Each calendar cell shows mean evaluated UTCI with categorical stress colouring.": "heatmap_note",
  "Stacked monthly classes partition the valid observed UTCI duration.": "monthly_note",
  "Background bands identify stress categories; each selected exposure is ranked independently by evaluated UTCI.": "duration_note",
  "Background bands classify monthly mean UTCI.": "pair_mean_note",
  "Bars show monthly mean hourly differences; the line shows the 95th percentile of hourly differences.": "pair_delta_note",
  "Threshold counts are cumulative: hours above 38 °C are also above 32 °C.": "pair_stress_note",
  "Each line is ranked independently over the same coincident valid hours.": "pair_duration_note",
  "Monthly MRT curves use paired UTCI evaluation hours and represent the selected shortwave and longwave environments.": "pair_mrt_note",
  "Temperature–radiant offset": "t_offset",
  "Wind–radiant offset": "v_offset",
  "Temperature–wind": "t_v",
  "Monthly thermal-stress duration": "stress",
  "Paired monthly mean UTCI": "monthly_pair",
  "Monthly direct-beam shading effect on UTCI": "monthly_delta",
  "Paired heat-stress exposure by threshold": "pair_stress",
  "Mean radiant temperature · sun and beam shade": "mrt",
  "Paired exposure duration curves": "pair_duration",
  "Coincident temperature, humidity and wind are required for the selected year.": "required"
}
LABELS.update({c:f"class_{i}" for i,c in enumerate(CLASSES)})
def msg(key,locale,**values):return tr("utci."+key,locale=locale,**values)
def shown(value,locale):
    if not isinstance(value,str):return value
    return msg(LABELS[value],locale) if value in LABELS else option_label(value,locale)
def n(v,locale,d=2):return format_number(float(v),locale=locale,decimals=d,grouping=True)
def coverage_caption(df,values,locale):
    rows=exposure_statistics(df,values)
    return msg("valid_caption",locale,values="; ".join(msg("coverage_item",locale,exposure=shown(r["Exposure"],locale),hours=hours(r["Valid hours"],locale),coverage=n(r["Period coverage [%]"],locale,1)) for _,r in rows.iterrows()))
def note(df,values,view,locale,exposure=None):
    if locale=="en":return utci_view_interpretation(df,values,view,exposure=exposure)
    if view in ("heatmap","stress","duration"):
        rows=exposure_statistics(df,values if exposure is None else values[[exposure]])
        parts=[]
        for _,r in rows.iterrows():
            exp=shown(r["Exposure"],locale)
            if not r["Valid hours"]:parts.append(msg("empty_exposure",locale,exposure=exp));continue
            parts.append(msg("distribution_note",locale,exposure=exp,hours=hours(r["Valid hours"],locale),coverage=n(r["Period coverage [%]"],locale,1),mean=n(r["Mean UTCI [°C]"],locale),p95=n(r["95th percentile [°C]"],locale),strong=hours(r["Hours >32 °C"],locale),very=hours(r["Hours >38 °C"],locale)))
        parts.append(msg({"heatmap":"heatmap_note","stress":"monthly_note","duration":"duration_note"}[view],locale))
        if view=="heatmap":parts.append(msg("stress_note",locale))
        return " ".join(parts)
    x=paired_exposure_statistics(df,values)
    if not x["paired_hours"]:return msg("no_pair",locale)
    parts=[msg("paired_note",locale,hours=hours(x["paired_hours"],locale),coverage=n(x["coverage_pct"],locale,1),mean=n(x["mean_difference_c"],locale),p95=n(x["p95_difference_c"],locale),**{k:hours(x[v],locale) for k,v in (("sun32","sun_above_32_h"),("shade32","shade_above_32_h"),("down32","downcross_32_h"),("sun38","sun_above_38_h"),("shade38","shade_above_38_h"))})]
    months=x["monthly"].loc[lambda a:a["count"]>0]
    if len(months):parts.append(msg("peak_month",locale,month=calendar_label(months["mean"].idxmax().strftime("%B %Y"),locale),peak=n(months["mean"].max(),locale)))
    parts.append(msg({"utci_pair":"pair_mean_note","utci_pair_delta":"pair_delta_note","utci_pair_stress":"pair_stress_note","utci_pair_duration":"pair_duration_note","utci_pair_mrt":"pair_mrt_note"}[view],locale))
    return " ".join(parts)
def sensitivity_note(axis,locale,*,temperature=30.,rh=50.,wind=1.,offset=0.):
    if locale=="en":return utci_sensitivity_interpretation(axis,temperature=temperature,rh=rh,wind=wind,offset=offset)
    key,value={"t_offset":("fixed_wind",wind),"v_offset":("fixed_t",temperature),"t_v":("fixed_offset",offset)}[LABELS[axis]]
    return msg("sens_note",locale,rh=threshold(rh,locale),fixed=msg(key,locale,value=threshold(value,locale)))+" "+msg("stress_note",locale)
def presentation(fig,locale,view,*,exposure=None,axis=None):
    from .chart_identity import freeze_chart_identity
    freeze_chart_identity(fig)
    if locale=="en":return fig
    names={c:shown(c,locale) for c in (*CLASSES,"Open sun","Direct-beam shade","Uniform radiant offset","Mean UTCI reduction","95th-percentile hourly reduction")}
    labels={k:shown(k,locale) for k in ("UTCI stress [°C]","Air temperature [°C]","10 m wind [m/s]","Radiant offset [K]","Equivalent MRT [°C]","Open sun minus shade [K]","UTCI threshold","Duration [h]","Date","Hour of day","Month","Hours","Observed hours")}
    if view in ("heatmap","stress","duration"):
        key="title_single";kw={"exposure":shown(exposure or "All exposures",locale),"view":msg(view,locale)}
    elif view=="sensitivity":key="title_sensitivity";kw={"axis":shown(axis,locale)}
    else:key={"utci_pair":"monthly_pair","utci_pair_delta":"monthly_delta","utci_pair_stress":"pair_stress","utci_pair_duration":"pair_duration","utci_pair_mrt":"mrt"}[view];kw={}
    for t in fig.data:
        if t.type=="heatmap" and t.colorbar.tickvals is not None:
            t.colorbar.ticktext=[shown(c,locale)+" · "+(msg("range_to",locale,low=r.split(" to ")[0],high=r.split(" to ")[1]) if " to " in r else r) for c,r in zip(CLASSES,RANGES)]
            t.colorbar.title.text=msg("stress_axis",locale)
        if getattr(t,"text",None) is not None:
            a=np.asarray(t.text,dtype=object)
            t.text=np.vectorize(lambda s:names.get(str(s),s),otypes=[object])(a).tolist()
        if t.hovertemplate:
            t.hovertemplate=t.hovertemplate.replace("Mean reduction:",msg("mean_delta",locale)+":").replace("Paired:",msg("paired_hours",locale)+":")
    if view=="utci_pair_stress":
        fig.update_xaxes(tickmode="array",tickvals=list(THRESHOLD_NAMES),ticktext=[msg("threshold_"+str(v),locale) for v in (26,32,38)])
    return mark_specific(fig,locale=locale,title_key="utci."+key,title_values=kw,names=names,labels=labels)
def display(fig,df,values,view,locale,*,exposure=None):
    if view=="duration" and exposure is None and len(values.columns)==1:exposure=values.columns[0]
    return presentation(fig,locale,view,exposure=exposure),note(df,values,view,locale,exposure)
def sensitivity_display(fig,axis,locale,**kwargs):
    return presentation(fig,locale,"sensitivity",axis=axis),sensitivity_note(axis,locale,**kwargs)
