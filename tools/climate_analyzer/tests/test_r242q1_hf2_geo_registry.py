"""Exact hourly binding and native category/date separation."""
from types import SimpleNamespace
import pandas as pd
import pytest
from epw_climate_analyzer import geosphere as geo,measured_science as science
from epw_climate_analyzer.geosphere_extra_fields import EXTRA,daily_native_kind,record_token_kind
from epw_climate_analyzer.measured_canonical import project,admission,normalized_export

def test_new_hourly_fields_exact_conversion():
    extra=EXTRA["klima-v2-1h"]
    codes=("so_h","tb100","tb200")
    meta={"parameters":[dict(name=c,unit=extra[c].unit,description=extra[c].description) for c in codes]}
    mapping=geo.supported_parameter_mapping(meta,resource_id="klima-v2-1h")
    idx=pd.date_range("2024-01-01",periods=2,freq="h",tz="UTC")
    frame=geo.provider_frame_to_canonical(pd.DataFrame({"so_h":[.25,.5],"tb100":[-1.,2.],"tb200":[3.,4.]},index=idx),mapping)
    assert frame.sunshine_duration_s.tolist()==[900.,1800.]
    assert frame.ground_temperature_1_00m_c.tolist()==[-1.,2.]
    assert frame.ground_temperature_2_00m_c.tolist()==[3.,4.]

def fixture(code,unit,desc,ref,values):
    f=pd.DataFrame({code:values},index=pd.date_range("2024-01-01",periods=len(values),freq="D",tz="UTC"))
    f.attrs.update(canonical_native_resolution="daily",geosphere_parameter_metadata={code:dict(unit=unit,description=desc,long_name=code,code_list_ref=ref)},
        r235_provider_binding={"provider":"geosphere","resolution":"daily","fields":[dict(native_id=code,output_column=code)]})
    return SimpleNamespace(data=f,climate_id="geosphere:fixture")

def test_cloud_cover_unknown_is_not_99_tenths():
    ds=fixture("bewm_i","1/10","Bewölkungsmenge zum Beobachtungstermin I (06 UTC)","c9",["0","10","99","-999","5"])
    f,refused=science.fields(ds);assert not refused
    x=f["bewm_i"];assert x.native_only and x.unit=="tenths"
    assert x.values.isna().tolist()==[False,False,True,True,False]
    assert x.values.dropna().tolist()==[0.,10.,5.]
    assert ds.data.bewm_i.iloc[2]=="99"
    assert "Histogram" in admission(x,project(x)).charts
    with pytest.raises(ValueError):science.exact_hourly(x)

def test_wind_sectors_are_not_degrees_or_mean():
    ds=fixture("dd32_i","","Windrichtung in 32 Sektoren, aus dem Stundenwert zum Beobachtungstermin I (06 UTC) 8=E,16=S, 24=W, 32=N, 0=Calme","",["0","32","8"])
    fs,refused=science.fields(ds);assert not refused
    f=fs["dd32_i"];assert f.native_only and f.values.tolist()==["0","32","8"]
    assert admission(f,project(f)).charts==("Category time series","Category frequency")
    assert b"32" in normalized_export(project(f),f)

def test_clock_and_calendar_tokens_are_record_only():
    assert record_token_kind("zeitx","hhmm","Zeitpunkt der maximalen Windgeschwindigkeit, Stundenwert")=="clock"
    assert record_token_kind("tag_tlmax","","Lufttemperatur in 2 m Höhe, Tag des Monats-Maximums")=="calendar_event"
    assert record_token_kind("tage_frost","d","Zahl der Frosttage") is None
    assert daily_native_kind("bewm_i","1/10","Bewölkungsmenge zum Beobachtungstermin I","changed") is None
