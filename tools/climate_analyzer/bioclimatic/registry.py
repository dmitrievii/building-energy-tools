"""Stable language-independent strategy identifiers and parameter metadata.
Reference defaults remain provisional except the five approved comfort values.
"""
from dataclasses import fields
from .geometry import Parameters

STRATEGIES=tuple((i,f'bioclimatic.strategy.cc{i:02d}') for i in range(1,17))
UNITS={'low':'°C','high':'°C','rh':'%','dew':'°C','wet':'°C','mass':'K','flush':'K','evap_eff':'1','vent_rh':'%','vent_wet':'°C','natural_extension':'K','fan_extension':'K','balance':'°C','wind_delta':'K','shade_radiation':'W/m²','mass_reduction':'K','solar_low':'W/m²','solar_high':'W/m²','solar_increment':'K','solar_low_lag':'h','solar_high_lag':'h','wind_min':'m/s','station_height':'m','building_height':'m','wind_cap':'m/s','wind_base':'m/s','wind_gain':'K'}
REFERENCE=Parameters(low=20,high=215/9,rh=80,dew=-25/9,wet=170/9)
APPROVED=frozenset(('low','high','rh','dew','wet'))
PARAMETERS=tuple(dict(id=x.name,message='bioclimatic.parameter.'+x.name,unit=UNITS[x.name],default=getattr(Parameters(),x.name),reference_si=getattr(REFERENCE,x.name),approved=x.name in APPROVED,source='Climate Consultant 6.0 CEC reference qualification') for x in fields(Parameters))
