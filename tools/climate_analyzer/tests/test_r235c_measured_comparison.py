from types import SimpleNamespace
import pandas as pd
import numpy as np
import pytest
from epw_climate_analyzer import measured_comparison as c, measured_science as s

def field(code="T",q="dry_bulb_temperature_c",stat="mean",res="annual",start="2020-01-01",values=(1.,2.,3.),bounds=False):
    idx=pd.date_range(start,periods=len(values),freq="YS" if res=="annual" else "h",tz="UTC")
    b=pd.DataFrame({"start":idx,"end":idx+pd.Timedelta(hours=1),"hours":1.},index=idx) if bounds else None
    return s.Field(code,q,s._unit(q),stat,res,"fixture",pd.Series(values,index=idx),b)

def entry(provider,f,station="001"):
    return c.Entry(provider+":"+station,station,provider,"fixture","official fixture",(f,),())

def test_three_provider_native_label_intersection_not_equivalence():
    records={"A":entry("geosphere",field("tl_mittel",stat="provider_mean")),
             "B":entry("dwd",field("JA_TT",start="2021-01-01",values=(5.,6.,7.))),
             "C":entry("meteoswiss:smn",field("tre200y0",values=(8.,np.nan,10.)))}
    key=c.choices(records)[0]
    result=c.align(records,{"A":"tl_mittel","B":"JA_TT","C":"tre200y0"},key)
    assert len(result["series"])==4 and len(result["common"])==2 and len(result["joint"])==1
    assert result["common"].loc[pd.Timestamp("2021-01-01",tz="UTC"),"C"]!=result["common"].loc[pd.Timestamp("2021-01-01",tz="UTC"),"C"]
    assert not result["exact"] and not result["same_method"]
    with pytest.raises(ValueError):c.differences(result,"A")

def test_incompatible_quantity_or_resolution_no_silent_reduction():
    a=entry("geosphere",field())
    assert not c.choices({"A":a,"B":entry("dwd",field(res="hourly"))})
    assert not c.choices({"A":a,"B":entry("dwd",field(q=s.TOTAL))})
    assert not c.choices({"A":a})

def test_exact_same_method_bounds_and_joint_valid_differences():
    a=field(res="hourly",bounds=True,start="2024-01-01")
    b=field(res="hourly",bounds=True,start="2024-01-01",values=(5.,np.nan,7.))
    records={"A":entry("meteoswiss:smn",a),"B":entry("meteoswiss:smn",b,"002")}
    key=c.choices(records)[0]
    result=c.align(records,{"A":"T","B":"T"},key)
    assert result["exact"] and c.differences(result,"A").B.tolist()==[4.,4.]
    records["B"]=entry("dwd",b)
    assert not c.align(records,{"A":"T","B":"T"},key)["exact"]

def test_basket_atomic_budget_and_active_climate_independent():
    active=object();state={"active_canonical_climate":active}
    a=entry("geosphere",field())
    assert c.put(state,"A",a)>0
    with pytest.raises(ValueError):c.put(state,"B",a,budget=1)
    assert set(c.basket(state))=={"A"} and state["active_canonical_climate"] is active
    c.put(state,"B",entry("dwd",field()))
    c.remove(state,"A")
    assert set(c.basket(state))=={"B"} and state["active_canonical_climate"] is active

def test_missing_joint_observations_and_ambiguous_source_field():
    a=field(values=(1.,np.nan,np.nan))
    b=field(values=(np.nan,2.,3.))
    records={"A":entry("geosphere",a),"B":entry("dwd",b)}
    result=c.align(records,{"A":"T","B":"T"},c.choices(records)[0])
    assert len(result["common"])==3 and result["joint"].empty and not result["exact"]
    records["A"]=c.Entry("geosphere:001","a","geosphere","fixture","",(a,a),())
    with pytest.raises(ValueError):c.align(records,{"A":"T","B":"T"},c.choices(records)[0])

def test_compact_projection_does_not_mutate_source():
    f=field();f.values.attrs["raw_source"]="fixture"
    copied=c._compact(f)
    copied.values.iloc[0]=10.
    assert f.values.iloc[0]==1. and f.values.attrs["raw_source"]=="fixture"
    assert not copied.values.attrs
