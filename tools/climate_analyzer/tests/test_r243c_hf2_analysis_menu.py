import pandas as pd
import pytest
from epw_climate_analyzer.canonical_analysis_menu import (
    DOMAINS,reference_groups,merge_options,heading,mode_label,select_analysis,standard_explorer_specs)
from epw_climate_analyzer.measured_science import Field

def field(code,quantity,unit,page,res="daily",values=(1.,2.)):
    idx=pd.to_datetime(["2020-01-01","2021-01-01"],utc=True)
    return Field(code,quantity,unit,"mean",res,"source reference",
        pd.Series(values,index=idx),domain=page)

@pytest.mark.parametrize("res",["10min","hourly","daily","monthly","annual"])
@pytest.mark.parametrize("page,quantity,unit",[
 ("Temperature","dry_bulb_temperature_c","°C"),
 ("Humidity and Psychrometrics","relative_humidity_pct","%"),
 ("Wind and Ventilation","wind_speed_m_s","m/s"),
 ("Solar and Radiation","global_horizontal_radiation_wh_m2","Wh/m²"),
 ("Sky and Daylight","sunshine_duration_s","s"),
 ("Precipitation and Snow","total_precipitation_depth_mm","mm"),
])
def test_reference_does_not_grant_specialized_physics(res,page,quantity,unit):
    f=field("test",quantity,unit,page,res)
    groups=reference_groups(page,{"test":f})
    assert tuple(groups)==(DOMAINS[page].explorer,)
    assert groups[DOMAINS[page].explorer]["test"] is f

def test_ground_and_precipitation_partition_keeps_all_source_ids():
    temp="Temperature";rain="Precipitation and Snow"
    fields={"air":field("air","dry_bulb_temperature_c","°C",temp),
        "ground":field("ground","ground_temperature_1_00m_c","°C",temp),
        "rr":field("rr","total_precipitation_depth_mm","mm",rain),
        "snow":field("snow","snow_depth_cm","cm",rain),
        "swe":field("swe","snow_water_equivalent_mm","mm",rain),
        "empty":field("empty","dry_bulb_temperature_c","°C",temp,values=(None,None))}
    groups=reference_groups(temp,fields)
    assert list(groups)==["Temperature variable explorer","Ground temperature"]
    assert list(groups["Ground temperature"])==["ground"]
    assert list(groups["Temperature variable explorer"])==["air"]
    groups=reference_groups(rain,fields)
    assert list(groups["Precipitation variable explorer"])==["rr","swe"]
    assert list(groups["Snow depth explorer"])==["snow"]

@pytest.mark.parametrize("locale",["en","de","es","ru"])
def test_shared_menu_real_widget_and_lock(locale):
    class Area:
        def selectbox(self,label,options,**kw):
            self.receipt=(label,options,kw)
            return state[kw["key"]]
    area=Area();page="Temperature"
    state={"temperature_analysis_type":"Degree days"}
    assert select_analysis(area,state,page,["Temperature variable explorer"],locale)=="Temperature variable explorer"
    assert area.receipt[2]["disabled"] is True
    assert area.receipt[2]["key"]==DOMAINS[page].key
    assert area.receipt[2]["format_func"]("Temperature variable explorer")==mode_label(page,"Temperature variable explorer",locale)
    assert select_analysis(area,state,page,["Temperature variable explorer","Ground temperature"],locale)=="Temperature variable explorer"
    assert not area.receipt[2]["disabled"]
    for p,spec in DOMAINS.items():
        assert heading(p,locale)
        assert mode_label(p,spec.explorer,locale)

def test_mixed_union_and_derived_identity():
    assert merge_options(["Liquid precipitation explorer","Precipitation totals"],["Precipitation variable explorer","Snow depth explorer"])==("Precipitation variable explorer","Precipitation totals","Snow depth explorer")
    f=field("rh","relative_humidity_pct","%","Humidity and Psychrometrics","hourly")
    df=pd.DataFrame({"relative_humidity_pct":[50.],"humidity_ratio_g_kg":[5.],"moist_air_enthalpy_kj_kg":[None]})
    specs={"Relative humidity":("relative_humidity_pct","%"),"Humidity ratio":("humidity_ratio_g_kg","g/kg dry air"),"Moist-air enthalpy":("moist_air_enthalpy_kj_kg","kJ/kg dry air")}
    assert standard_explorer_specs("Humidity variable explorer",df,specs,{"rh":f})=={"Humidity ratio":specs["Humidity ratio"]}
