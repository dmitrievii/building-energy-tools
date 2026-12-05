"""Exact R2.41 live-census residual fixed GeoSphere fields.

Evidence: GitHub Actions run 47554050606, artifact 15947101434.
Distinct vector/scalar wind, reduced/station pressure and measurement
heights are maintained. The hourly tsmin long name says minimum while
description says hourly measurement; retain source-defined identity.
Clock values are not numeric physical quantities.
"""
from dataclasses import dataclass

@dataclass(frozen=True)
class Extra:
    output:str
    unit:str
    description:str
    statistic:str
    factor:float=1.
    native_only:bool=False

COMMON={
 "pred":("sea_level_pressure_provider_reduced_pa","hPa",100.),
}
EXTRA={
"klima-v2-10min":{
 "ff":Extra("wind_vector_mean_speed_m_s","m/s","Windgeschwindigkeit in 10m Höhe, vektorieller 10-Minuten-Mittelwert","vector_mean"),
 "pred":Extra("sea_level_pressure_provider_reduced_pa","hPa","Reduzierter Luftdruck: berechneter 10-Minutenwert","sample",100.),
 "ts":Extra("air_temperature_0_05m_c","°C","Lufttemperatur in 5 cm Höhe, 10-Minuten-Messwert","sample"),
 "tsmax":Extra("air_temperature_0_05m_max_c","°C","Lufttemperatur in 5 cm Höhe, 10-Minuten-Maximalwert","max"),
 "tsmin":Extra("air_temperature_0_05m_min_c","°C","Lufttemperatur in 5 cm Höhe, 10-Minuten-Minimalwert","min"),
 "zeitx":Extra("geosphere_gust_time_native","","Zeitpunkt der maximalen Windgeschwindigkeit (Spitzenböe) in 10m Höhe, 10-Minuten-Wert","provider_defined",native_only=True),
},
"klima-v2-1h":{
 "pred":Extra("sea_level_pressure_provider_reduced_pa","hPa","Reduzierter Luftdruck: berechneter Stundenwert","sample",100.),
 "tsmin":Extra("air_temperature_0_05m_provider_reference_c","°C","Lufttemperatur in 5 cm Höhe, Stunden-Messwert","provider_defined"),
 "zeitx":Extra("geosphere_gust_time_native","hhmm","Zeitpunkt der maximalen Windgeschwindigkeit (Spitzenböe), Stundenwert","provider_defined",native_only=True),
}}
NUMERIC_UNITS={e.output:("Pa" if e.unit=="hPa" else e.unit) for fields in EXTRA.values() for e in fields.values() if not e.native_only}

def exact(resource,code,parameter):
    e=EXTRA.get(resource,{}).get(code)
    if e is None:return
    norm=lambda s:" ".join(str(s).split()).casefold()
    if norm(parameter.description)!=norm(e.description) or norm(parameter.unit)!=norm(e.unit):
        raise ValueError("Unreconciled GeoSphere R2.42A source metadata: "+resource+"/"+code)

def is_count(code,unit,desc):
    # The official descriptions explicitly state counts, not dates.
    return (unit in ("","d","Anzahl") and code.startswith("tage_")
            and any(s in desc.casefold() for s in ("zahl der","anzahl","zahl von")))

def is_native_token(code,unit,desc="",code_list_ref=""):
    """Clock/date/nominal tokens, not a scalar climate measurement."""
    if code.endswith("_flag"):return False
    if code=="zeitx":return True
    if is_count(code,unit,desc):return False
    return bool(code_list_ref) or unit in ("code","bool","hhmm") or (
        unit in ("","d") and (code.startswith("tag_") or bool(desc) and unit==""))

def native_token_fields(parameters,selected):
    return tuple(c for c in selected if c in parameters and
        is_native_token(c,parameters[c].unit,parameters[c].description,parameters[c].code_list_ref))
