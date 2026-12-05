"""Official DWD v24.03 residual 10-minute fields, historical archives only.

Evidence: R2.41 artifact 15947101434; DWD 10min descriptions for air_temperature,
extreme_temperature, extreme_wind, precipitation (2024-03-29).
The wind_test directory has no independent published description in the census:
FF/DD duplicates and SLA/SLO remain unresolved and are not normal wind aliases.
"""
from dataclasses import dataclass

@dataclass(frozen=True)
class Field:
    quantity:str
    unit:str
    statistic:str
    group:str
    description:str

TEMP="Temperature"
HUMIDITY="Humidity and Psychrometrics"
WIND="Wind and Ventilation"
RAIN="Precipitation and Snow"
FIELDS={
"TM5_10":Field("air_temperature_0_05m_c","°C","sample",TEMP,"Instantaneous air temperature at 5 cm"),
"TD_10":Field("dwd_calculated_dew_point_temperature_c","°C","provider_reference_value",HUMIDITY,"DWD calculated dew point from 2 m temperature and relative humidity; not independent measurement"),
"TX_10":Field("dry_bulb_temperature_max_c","°C","max",TEMP,"Maximum air temperature at 2 m in preceding 10 minutes"),
"TX5_10":Field("air_temperature_0_05m_max_c","°C","max",TEMP,"Maximum air temperature at 5 cm in preceding 10 minutes"),
"TN_10":Field("dry_bulb_temperature_min_c","°C","min",TEMP,"Minimum air temperature at 2 m in preceding 10 minutes"),
"TN5_10":Field("air_temperature_0_05m_min_c","°C","min",TEMP,"Minimum air temperature at 5 cm in preceding 10 minutes"),
"FX_10":Field("wind_gust_speed_m_s","m/s","max",WIND,"Maximum wind speed in preceding 10 minutes"),
"FNX_10":Field("wind_speed_min_m_s","m/s","min",WIND,"Minimum wind speed in preceding 10 minutes"),
"FMX_10":Field("wind_speed_max_minute_mean_of_3s_maxima_m_s","m/s","max",WIND,"Maximum of one-minute means of three-second maxima in preceding 10 minutes"),
"DX_10":Field("wind_gust_direction_deg","°","paired_max_direction",WIND,"Direction paired with maximum wind speed; not mean direction"),
"RWS_IND_10":Field("dwd_precipitation_indicator","code","category",RAIN,"Original report code; interpretation depends on QN; 0/1 and legacy heating codes 2/3 are retained"),
}
BY_QUANTITY={f.quantity:f for f in FIELDS.values()}
CATEGORICAL=frozenset(("dwd_precipitation_indicator",))
CIRCULAR=frozenset(("wind_direction_deg","wind_gust_direction_deg"))
EXCLUDED={"wind_test":{"reason":"No independent official product description; duplicated FF/DD and unresolved SLA/SLO semantics; not admitted to historical production","fields":["SLA_10","SLO_10","FF_10","DD_10"]}}
def mapping(*codes):
    return {c:(FIELDS[c].quantity,1.) for c in codes}
