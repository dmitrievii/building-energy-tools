"""DWD CDC hourly source-specific residual registry (v24.03, 2024-03-29).

All 15 documented hourly products. Duplicate physical quantities retain
independent output identities. Never substitute moisture P_STD for measured
P0 or SYNOP FF for full-hour F. Source-category tokens remain strings.
References: official DESCRIPTION_obsgermany_climate_hourly_<product>_en.pdf.
"""
from dataclasses import dataclass

@dataclass(frozen=True)
class Field:
    quantity:str
    native_unit:str
    unit:str
    statistic:str
    group:str
    label:str
    factor:float=1.
    minimum:float|None=None
    maximum:float|None=None

T="Temperature";H="Humidity and Psychrometrics";W="Wind and Ventilation"
S="Sky and Daylight";R="Solar and Radiation";P="Precipitation and Snow"
F={}
def add(product,code,q,unit,group,label,*,stat="provider_reference_value",target=None,factor=1.,lo=None,hi=None):
    F[product,code]=Field(q,unit,target or unit,stat,group,label,factor,lo,hi)
def cat(product,code,q,group,label):
    add(product,code,q,"code",group,label,stat="category")

add("pressure","P","sea_level_pressure_dwd_pa","hPa",H,"Sea-level pressure (DWD P)",target="Pa",factor=100.,lo=30000,hi=120000)
for depth in (2,5):
    add("soil_temperature",f"V_TE{depth:03d}",f"ground_temperature_0_{depth:02d}m_c","°C",T,f"Soil temperature at {depth} cm",lo=-273.15)
cat("precipitation","RS_IND","dwd_hourly_precipitation_indicator",P,"Precipitation indicator (RS_IND)")
cat("precipitation","WRTR","dwd_hourly_precipitation_form",P,"Precipitation form (WRTR; code 9 unascertainable)")
add("solar","SD_LBERG","dwd_solar_sunshine_duration_s","min",S,"Sunshine duration (ST product)",stat="sum",target="s",factor=60.,lo=0,hi=3600)
add("solar","ZENIT","dwd_solar_zenith_deg","°",R,"Solar zenith angle at interval midpoint",target="deg",lo=0,hi=180)
# MESS_DATUM_WOZ is an ancillary reference-time label, not a meteorological
# measurement. The existing ST parser retains it verbatim with offsets.
for product,suffix in (("cloud_type","cloud_type"),("cloudiness","cloudiness")):
    add(product,"V_N",f"dwd_{suffix}_total_sky_cover_tenths","1/8",S,f"Total cloud cover ({product})",target="tenths",factor=1.25,lo=0,hi=10)
    cat(product,"V_N_I",f"dwd_{suffix}_cloud_observation_method",S,f"Cloud observation method ({product}; P/I)")
for layer in range(1,5):
    prefix=f"V_S{layer}_";q=f"dwd_cloud_layer_{layer}_"
    cat("cloud_type",prefix+"CS",q+"type_code",S,f"Cloud layer {layer}: type code")
    cat("cloud_type",prefix+"CSA",q+"type_abbreviation",S,f"Cloud layer {layer}: type abbreviation")
    add("cloud_type",prefix+"HHS",q+"base_height_m","m",S,f"Cloud layer {layer}: base height",lo=0)
    add("cloud_type",prefix+"NS",q+"cover_tenths","1/8",S,f"Cloud layer {layer}: cover",target="tenths",factor=1.25,lo=0,hi=10)
add("dew_point","TT","dry_bulb_temperature_dwd_td_c","°C",T,"Air temperature (TD product)",lo=-273.15)
add("dew_point","TD","dew_point_temperature_c","°C",H,"Dew point temperature (TD product)",lo=-273.15)
add("moisture","ABSF_STD","absolute_humidity_dwd_calculated_g_m3","g/m³",H,"Calculated absolute humidity (TF)",lo=0)
add("moisture","VP_STD","vapour_pressure_dwd_calculated_pa","hPa",H,"Calculated vapour pressure (TF)",target="Pa",factor=100.,lo=0)
add("moisture","TF_STD","wet_bulb_temperature_dwd_calculated_c","°C",H,"Calculated wet-bulb temperature (TF)",lo=-273.15)
add("moisture","P_STD","dwd_moisture_barometric_pressure_pa","hPa",H,"Published barometric pressure (TF; not independently verified P0)",target="Pa",factor=100.,lo=30000,hi=120000)
add("moisture","TT_STD","dry_bulb_temperature_dwd_tf_c","°C",T,"Air temperature at 2 m (TF product)",lo=-273.15)
add("moisture","RF_STD","relative_humidity_dwd_tf_pct","%",H,"Relative humidity (TF product)",lo=0,hi=100)
add("moisture","TD_STD","dew_point_temperature_dwd_tf_c","°C",H,"Dew point temperature (TF product)",lo=-273.15)
add("visibility","V_VV","dwd_visibility_m","m",S,"Visibility range",lo=0)
cat("visibility","V_VV_I","dwd_visibility_observation_method",S,"Visibility observation method (P/I)")
cat("weather_phenomena","WW","dwd_weather_phenomenon_code",P,"Weather report code (WW)")
cat("weather_phenomena","WW_TEXT","dwd_weather_phenomenon_text",P,"Original weather report description")
add("wind_synop","FF","wind_speed_dwd_synop_m_s","m/s",W,"Synoptic wind speed (not full-hour F)",lo=0)
add("wind_synop","DD","wind_direction_dwd_synop_deg","°",W,"Synoptic wind direction",stat="direction",target="deg",lo=0,hi=360)

BY_QUANTITY={f.quantity:f for f in F.values()}
CATEGORICAL=frozenset(q for q,f in BY_QUANTITY.items() if f.statistic=="category")
def mapping(product):
    return {code:(f.quantity,f.factor) for (p,code),f in F.items() if p==product}
def parse_token(raw):
    # No NA coercion of valid strings or numerical codes such as "0".
    v=raw.astype("string").str.strip()
    return v.mask(v.isin(("", "-999","-999.0")))
def project_values(q,values):
    import pandas as pd
    import numpy as np
    spec=BY_QUANTITY[q]
    if spec.statistic=="category":
        v=parse_token(values)
        # A reported unknown is still an original code, not a physical value.
        # Keep WRTR=9 and WW=-1 visible as report tokens, not verified events.
        return v
    v=pd.to_numeric(values,errors="coerce").astype(float)
    v=v.where(np.isfinite(v))
    if spec.minimum is not None:v=v.where(v>=spec.minimum)
    if spec.maximum is not None:v=v.where(v<=spec.maximum)
    return v
