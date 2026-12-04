"""R2.35 HF1 native table identities, explicit flag requests and projection."""
from types import SimpleNamespace
from datetime import date
import pandas as pd
import pytest
from epw_climate_analyzer import measured_variable_table as t
from epw_climate_analyzer import quality_policy as qc
from epw_climate_analyzer.temporal_contract import Resolution
from epw_climate_analyzer.dwd_provider import COLLECTIONS

def test_independent_selection_and_shared_group():
    rows=(t.Row("a","°C","dry_bulb_temperature_c","mean","Air temperature","QN_4"),
          t.Row("b","%","relative_humidity_pct","mean","Humidity","QN_4"),
          t.Row("c","mm","total_precipitation_depth_mm","sum","Precipitation","QN_6"),
          t.Row("d","°C","","provider_defined","Other"))
    assert t.admitted(rows,["a","b","d"],[]) == (("a","b","d"),())
    assert t.admitted(rows,["a","b"],["QN_4","QN_6"]) == (("a","b"),("QN_4",))
    assert t.admitted(rows,["c"],["QN_4"]) == (("c",),())
    assert t.admitted(rows,["a"],["QN_4"]) == (("a",),("QN_4",))
    assert len({t.name(rows[0],lang) for lang in t.LANGS})==4
    assert len({t.stat(rows[0],lang) for lang in t.LANGS})==4
    assert t.name(rows[3],"ru")=="Other"

@pytest.mark.parametrize("key",COLLECTIONS)
def test_dwd_flags_group_projection(key):
    if key.resolution in (Resolution.TEN_MINUTE,Resolution.HOURLY):
        a,b="quality_flag__dwd_air_temperature_QN","quality_flag__dwd_wind_QN"
        chosen="air_temperature"
    else:a,b="QN_4","QN_6";chosen="QN_4"
    raw=pd.DataFrame({"temperature":[1.],a:[1],b:[2],"dwd_precipitation_indicator":[0]})
    assert t.dwd_retained_columns(raw,key,[])==((a,b),())
    assert t.dwd_retained_columns(raw,key,[chosen])==((a,b),(a,))
    assert list(raw.columns)==["temperature",a,b,"dwd_precipitation_indicator"]

def test_optional_qc_does_not_certify_unflagged_values():
    f=pd.DataFrame({"temperature":[10.,11.],"humidity":[60.,70.],"quality_flag__tl":[10,0]})
    f.attrs.update(r235_hf1_quality={"requested":("tl_flag",)},geosphere_provider_to_canonical={"tl":"temperature","rf":"humidity"})
    out=qc.apply_quality_policy(f,"checked")
    assert out.temperature.notna().tolist()==[True,False]
    assert out.humidity.isna().all()
    pd.testing.assert_frame_equal(qc.apply_quality_policy(f,"all"),f,check_flags=False)
    assert f.humidity.notna().all()

def test_geo_flag_admission_and_source_name():
    from epw_climate_analyzer import measured_integration as at
    from epw_climate_analyzer.provider_contract import Statistic
    k=next(k for k in at.AT_KEYS if k.resolution==Resolution.HOURLY)
    vars={"tl":SimpleNamespace(canonical_id="dry_bulb_temperature_c",statistic=Statistic.PROVIDER_DEFINED)}
    params={"tl":SimpleNamespace(unit="°C",long_name="Lufttemperatur",description="Lufttemperatur 2m"),
            "tl_flag":SimpleNamespace(unit="code")}
    rows=t.at_rows(k,vars,params)
    assert rows[0].quality=="tl_flag" and t.name(rows[0],"ru")!="tl"
    assert t.admitted(rows,["tl"],[])==(("tl",),())
    assert t.admitted(rows,["tl"],["tl_flag"])==(("tl",),("tl_flag",))
    params["tl_flag"].unit="unknown"
    assert t.at_rows(k,vars,params)[0].quality==""

def test_swiss_unverified_flags_and_statistic():
    rows=t.swiss_rows("smn",{"tre200h0":{"status":"matched","unit":"°C","description":"Air temperature; hourly mean"}})
    assert rows[0].quality=="" and rows[0].statistic=="mean"
    assert t.name(rows[0],"de")!="tre200h0"
