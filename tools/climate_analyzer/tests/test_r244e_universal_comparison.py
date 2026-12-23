from types import SimpleNamespace
import numpy as np
import pandas as pd
import pytest
from epw_climate_analyzer import universal_comparison as u,measured_comparison as c
from epw_climate_analyzer.measured_science import Field

Q="dry_bulb_temperature_c"
def frame():
    idx=pd.date_range("2020-01-01",periods=366*24,freq="h")
    return pd.DataFrame({Q:np.arange(len(idx),dtype=float)},index=idx)

def entry(res="annual",stat="mean",code="T",unit="°C",start="1990-01-01"):
    idx=pd.date_range(start,periods=3,freq={"hourly":"h","daily":"D","monthly":"MS","annual":"YS","10min":"10min"}[res],tz="UTC")
    f=Field(code,Q,unit,stat,res,"Published labels",pd.Series([1.,np.nan,3.],index=idx))
    return c.Entry("dwd:001","Measured","dwd","fixture","source",(f,),())

def test_dynamic_basket_and_alignment_beyond_three():
    state={}
    for i in range(5):c.put(state,c.slot_id(i),entry())
    assert c.slots(state)==("A","B","C","D","E","F")
    records=c.basket(state)
    result=c.align(records,{k:"T" for k in records},c.choices(records)[0])
    assert list(result["common"])==list("ABCDE")
    assert len(result["joint"])==2 and not result["exact"]
    assert c.slot_id(26)=="AA"
    c.remove(state,"B")
    assert c.slots(state)==("A","B","C","D","E")

def test_joint_budget_atomic():
    state={"comparison_climate_payloads":[{"payload":b"x"*4096}]}
    with pytest.raises(ValueError):c.put(state,"A",entry(),budget=1)
    assert not c.basket(state)
    c.put(state,"A",entry())
    with pytest.raises(ValueError):u.admit_payloads(state,[{"payload":b"x"*4096}],budget=1)
    assert state["comparison_climate_payloads"][0]["payload"]==b"x"*4096

def test_navigation_admission():
    assert not u.navigation_available({})
    assert u.navigation_available({},object())
    assert u.navigation_available({},None,SimpleNamespace(climate_id="dwd:001"))
    assert not u.navigation_available({},None,SimpleNamespace(climate_id="generated:001"))
    state={c.KEY:{"A":entry()},"comparison_climate_payloads":[{"payload":b"fixture"}]}
    assert not u.navigation_available(state)
    assert u.navigation_available(state,object())
    assert u.navigation_available(state,None,SimpleNamespace(climate_id="dwd:001"))
    assert not u.navigation_available(state)
    assert "A" in c.basket(state)
    assert state["comparison_climate_payloads"][0]["payload"]==b"fixture"

@pytest.mark.parametrize("res,count",[("hourly",8784),("daily",366),("monthly",12),("annual",1)])
def test_mixed_calendar_independent_no_alignment(res,count):
    f=frame();records={"A":entry(res)}
    key=(Q,"°C",res)
    assert u.mixed_choices({"EPW:x":f},records)==(key,)
    result=u.independent_records({"EPW:x":f},records,{"A":"T"},key)
    assert len(result[0][2])==count
    assert len(result[1][2])==3 and result[1][2].isna().sum()==1
    assert result[0][2].index.tz is None and result[1][2].index.tz is not None
    assert result[0][2].index.year.min()==2020 and result[1][2].index.year.min()==1990

def test_incomplete_calendar_period_not_fabricated():
    f=frame();f.iloc[0,0]=np.nan
    assert pd.isna(u.epw_values(f,(Q,"°C","annual")).iloc[0])
    assert u.epw_values(f,(Q,"°C","monthly")).isna().sum()==1
    assert u.epw_values(f,(Q,"°C","daily")).isna().sum()==1
    assert not u.mixed_choices({"EPW:x":f},{"A":entry()})

@pytest.mark.parametrize("res,stat,unit",[("10min","mean","°C"),("annual","max","°C"),("annual","mean","K"),("annual","category","°C")])
def test_unqualified_mixed_refused(res,stat,unit):
    assert not u.mixed_choices({"EPW:x":frame()},{"A":entry(res,stat,unit=unit)})

def test_mixed_export_retains_independent_source_identity():
    f=frame();records={"A":entry()}
    key=(Q,"°C","annual")
    data=u.independent_records({"EPW:x":f},records,{"A":"T"},key)
    table=u.independent_export(data,{"EPW:x":f},key)
    assert len(table)==4
    assert set(table.time_kind)=={"epw_typical_local_label","historical_reference_label"}
    assert table.loc[table.source_id=="EPW:x","source_label"].iloc[0].startswith("2020")
    assert table.loc[table.source_id=="A","source_label"].iloc[0].startswith("1990")
    assert table.value.isna().sum()==1
