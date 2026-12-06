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
 "so_h":Extra("sunshine_duration_s","h","Sonnenscheindauer, Stundensumme","sum",3600.),
 "tb100":Extra("ground_temperature_1_00m_c","°C","Erdbodentemperatur in 100 cm Tiefe, Stunden-Messwert","sample"),
 "tb200":Extra("ground_temperature_2_00m_c","°C","Erdbodentemperatur in 200 cm Tiefe, Stunden-Messwert","sample"),
 "pred":Extra("sea_level_pressure_provider_reduced_pa","hPa","Reduzierter Luftdruck: berechneter Stundenwert","sample",100.),
 "tsmin":Extra("air_temperature_0_05m_provider_reference_c","°C","Lufttemperatur in 5 cm Höhe, Stunden-Messwert","provider_defined"),
 "zeitx":Extra("geosphere_gust_time_native","hhmm","Zeitpunkt der maximalen Windgeschwindigkeit (Spitzenböe), Stundenwert","provider_defined",native_only=True),
}}
NUMERIC_UNITS={e.output:("Pa" if e.unit=="hPa" else "s" if e.output=="sunshine_duration_s" else e.unit) for fields in EXTRA.values() for e in fields.values() if not e.native_only}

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


# Exact daily families and code-list identities from the admitted Q0 catalogue
# and official R2.42Q1 HF1 census. Numeric cloud cover is a special case:
# c9 explicitly identifies 0..10 tenths and 99 (no information).
def daily_native_kind(code,unit,desc,code_list_ref=""):
    import re
    unit=str(unit).strip()
    if not desc:return None
    if re.fullmatch(r"bewm_(i|ii|iii)",code) and unit=="1/10" and code_list_ref=="c9" and desc.startswith("Bewölkungsmenge zum Beobachtungstermin "):
        return "cloud_tenths"
    if re.fullmatch(r"bewd_(i|ii|iii)",code) and unit=="code" and code_list_ref=="c10" and desc.startswith("Bewölkungsdichte zum Beobachtungstermin "):
        return "sky_category"
    if re.fullmatch(r"dd32_(i|ii|iii)",code) and not unit and not code_list_ref and desc.startswith("Windrichtung in 32 Sektoren,"):
        return "wind_sector_category"
    if re.fullmatch(r"erdb_(i|ii|iii)",code) and unit=="code" and code_list_ref=="c12" and desc.startswith("Erdbodenzustand zum Beobachtungstermin "):
        return "surface_category"
    if code in ("bft6","bft8","gew","glatt","nebel","raureif","reif","tau") and unit=="bool" and code_list_ref=="c11":
        return "wind_category" if code.startswith("bft") else "weather_category"
    if code in ("rra_manu","rra_manu_i","rra_manu_iii") and unit=="code" and code_list_ref=="c13" and desc.startswith("Niederschlagsart"):
        return "weather_category"
    if code=="sha_manu" and unit=="code" and code_list_ref=="c14" and desc.startswith("Schneeart"):
        return "weather_category"
    return None

def record_token_kind(code,unit,desc,code_list_ref=""):
    """Clock and date tokens have a native table/export, not arithmetic plots."""
    unit=str(unit).strip()
    if code=="zeitx" and unit in ("","hhmm") and desc.startswith("Zeitpunkt der maximalen Windgeschwindigkeit"):
        return "clock"
    if code.startswith("tag_") and unit in ("","d") and desc and not code_list_ref:
        return "calendar_event"
    return None
