"""Shared analysis-type vocabulary and capability admission.

A native reference record does not grant interval physics. Keep native fields
in the existing domain explorers; only already-qualified specialized
operators may add an analysis type. The EPW/hourly caller supplies its
existing physically admitted options, not a second provider-specific menu.
"""
from dataclasses import dataclass

@dataclass(frozen=True)
class DomainMenu:
    key:str
    explorer:str

DOMAINS={
 "Temperature":DomainMenu("temperature_analysis_type","Temperature variable explorer"),
 "Humidity and Psychrometrics":DomainMenu("humidity_analysis_type","Humidity variable explorer"),
 "Wind and Ventilation":DomainMenu("wind_analysis_type","Wind variable explorer"),
 "Solar and Radiation":DomainMenu("r223_solar_analysis","Radiation variable explorer"),
 "Sky and Daylight":DomainMenu("sky_daylight_analysis","Sky and daylight explorer"),
 "Precipitation and Snow":DomainMenu("precipitation_analysis","Precipitation variable explorer"),
}
ALIASES={"Liquid precipitation explorer":"Precipitation variable explorer",
         "Horizontal irradiance explorer":"Radiation variable explorer",
         "Temperature vs GHI":"Solar scatter relationships"}
GROUND_NATIVE="Measured ground temperature explorer"
EXPLORER_VARIABLES={
 "Temperature variable explorer":("Dry-bulb temperature","Dry-bulb temperature minimum","Dry-bulb temperature maximum","Dew-point temperature","Wet-bulb temperature"),
 "Humidity variable explorer":("Relative humidity","Humidity ratio","Dew-point temperature","Moist-air enthalpy","Specific volume","Moist-air density"),
 "Wind variable explorer":("Wind speed","Wind direction","Wind gust speed","Wind gust direction"),
 "Radiation variable explorer":("Global horizontal radiation","Direct normal radiation","Diffuse horizontal radiation","Diffuse radiation fraction"),
 "Sky and daylight explorer":("Total sky cover","Opaque sky cover","Global horizontal illuminance","Direct normal illuminance","Diffuse horizontal illuminance","Sunshine duration"),
 "Precipitation variable explorer":("Liquid precipitation depth","Precipitation duration"),
 "Snow depth explorer":("Snow depth",),
}

def reference_groups(page,fields):
    from .measured_science import group_for
    if page not in DOMAINS:return {}
    groups={}
    primary=DOMAINS[page].explorer
    for code,field in fields.items():
        if group_for(field)!=page or not field.values.notna().any():continue
        mode=primary
        if page=="Temperature" and field.quantity.startswith("ground_temperature_"):
            mode="Ground temperature"
        elif page=="Precipitation and Snow" and "snow_depth" in field.quantity and field.unit=="cm":
            mode="Snow depth explorer"
        groups.setdefault(mode,{})[code]=field
    order=(primary,"Ground temperature","Snow depth explorer")
    return {m:groups[m] for m in order if m in groups}

def merge_options(physical,reference=()):
    result=[]
    for mode in (*physical,*reference):
        canonical=ALIASES.get(mode,mode)
        if canonical not in result:result.append(canonical)
    return tuple(result)

def mode_label(page,value,locale):
    from .i18n import tr
    if value==GROUND_NATIVE:return tr("ground.mode.native_explorer",locale=locale)
    if value=="Precipitation variable explorer":return tr("precip.variable_explorer",locale=locale)
    if page=="Temperature":
        from .i18n.temperature import analysis_label
        return analysis_label(value,locale)
    if page=="Humidity and Psychrometrics":
        from .i18n.humidity import analysis_label
        return analysis_label(value,locale)
    if page=="Wind and Ventilation":
        from .i18n.wind import label
        return label(value,locale)
    if page=="Solar and Radiation":
        from .i18n.solar import label
        return label(value,locale)
    if page=="Sky and Daylight":
        from .i18n.sky import label
        return label(value,locale)
    if page=="Precipitation and Snow":
        from .i18n.precipitation import label
        return label(value,locale)
    raise KeyError(page)

def heading(page,locale):
    from .i18n import tr
    if page=="Temperature":return tr("temperature.heading",locale=locale)
    if page=="Humidity and Psychrometrics":return tr("humidity.heading",locale=locale)
    if page=="Wind and Ventilation":return mode_label(page,"Wind and ventilation climate",locale)
    if page=="Solar and Radiation":return mode_label(page,"Solar, radiation and façade analysis",locale)
    if page=="Sky and Daylight":
        from .i18n.sky import msg
        return msg("heading",locale)
    if page=="Precipitation and Snow":
        from .i18n.precipitation import msg
        return msg("heading",locale)
    raise KeyError(page)

def select_analysis(area,state,page,options,locale):
    from .i18n import tr
    options=merge_options(options)
    if not options:raise ValueError("No admitted analysis")
    key=DOMAINS[page].key
    selected=ALIASES.get(state.get(key),state.get(key))
    if selected not in options:selected=options[0]
    if state.get(key)!=selected:state[key]=selected
    # Keep the canonical native widget key, including existing EPW state.
    return area.selectbox(tr("common.analysis_type",locale=locale),options,
        key=key,format_func=lambda v:mode_label(page,v,locale),disabled=len(options)==1)

def standard_explorer_specs(mode,frame,variables,fields):
    """Keep the original hourly explorer's additional derived quantities.

    A source quantity wins over an identically identified derived variable.
    Distinct native statistics/codes are not collapsed by display name.
    """
    import pandas as pd
    represented={(f.quantity,f.unit) for f in fields.values()}
    return {label:variables[label] for label in EXPLORER_VARIABLES.get(mode,())
            if label in variables and variables[label] not in represented
            and variables[label][0] in frame
            and pd.to_numeric(frame[variables[label][0]],errors="coerce").notna().any()}
