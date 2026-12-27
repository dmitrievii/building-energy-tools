"""R2.42D native daily product registration, union and source statistics."""
from datetime import date
import numpy as np
import pandas as pd
import pytest
from epw_climate_analyzer import dwd_daily as d,dwd_calendar as kl,measured_science as science
from epw_climate_analyzer.dwd_provider import DWDProviderAdapter,COLLECTIONS
from epw_climate_analyzer.dwd_universal_ui import load_dataset
from epw_climate_analyzer.provider_contract import StationKey
from epw_climate_analyzer.measured_parameter_order import ordered,dwd_availability
from epw_climate_analyzer.measured_variable_table import dwd_rows
from epw_climate_analyzer.measured_canonical import project,admission,categorical_figure,normalized_export
from epw_climate_analyzer.observation_coverage import ATTR
from epw_climate_analyzer import measured_startup as store
from test_r234d_provider import fixture,zipped

KEY=COLLECTIONS[2];DAY=date(2024,2,28);LAST=date(2024,3,1)
def archive(p,a=date(2020,1,1),b=date(2025,12,31),sid="00044"):
    return kl.Archive("daily",sid,a,b,"fixture://"+p,p)
def sample(p,codes=None):
    fs=kl.DAILY if p=="kl" else d.FIELDS[p]
    cols=list(fs) if codes is None else list(codes)
    qn="QN_4" if p=="kl" else next((fs[c].quality_group for c in cols if fs[c].quality_group),"QN_1")
    def value(c,i):
        if i==2:return "-999"
        if c=="RSKF" or getattr(fs[c],"statistic","")=="category":return ("0","1")[i]
        return ("0","2")[i]
    rows=[["44",stamp,"10",*[value(c,i) for c in cols],"eor"] for i,stamp in enumerate(("20240228","20240229","20240301"))]
    return zipped(";".join(["STATIONS_ID","MESS_DATUM",qn,*cols,"eor"])+"\n"+"\n".join(";".join(r) for r in rows)+"\n")

def test_source_scope():
    assert len(d.PRODUCTS)==7 and len(kl.DAILY)+sum(map(len,d.FIELDS.values()))==44
    assert len(d.BY_QUANTITY)==30
    assert d.FIELDS["water_equiv"]["WASH_6"].statistic!="sum"
    assert d.FIELDS["more_precip"]["NSH_TAG"].statistic!="sum"
    assert d.FIELDS["solar"]["FG_STRAHL"].factor==10000/3600

@pytest.mark.parametrize("p",d.PRODUCTS)
def test_all_daily_catalogue_names(p):
    md,_=fixture(KEY)
    name=d.PREFIX[p]+"_00044"+("_row.zip" if p=="solar" else "_20200101_20251231_hist.zip")
    a=d.parse_index(p,f'<a href="{name}">ZIP</a>',md)[0]
    assert a.product==p and a.station_id=="00044"
    assert a.url==d.directory(p)+name
    assert a.start==date(2020,1,1) and a.end==date(2025,12,31)
    assert store._decode(store._encode(a))==a

@pytest.mark.parametrize("p",tuple(d.FIELDS))
def test_daily_product_native_and_chart_contract(p):
    md,_=fixture(KEY);a=archive(p)
    adapter=DWDProviderAdapter(catalogue_loader=lambda _:(md,(a,)),calendar_get=lambda _:sample(p))
    selected=tuple(v.native_id for v in adapter.variables(StationKey(KEY,"00044")))
    assert selected==tuple(p+":"+c for c in d.FIELDS[p])
    ds=load_dataset(adapter,KEY,"00044",selected,DAY,LAST)
    fs,refused=science.fields(ds)
    assert not refused and set(fs)==set(selected)
    assert len(ds.data)==3 and ds.data.attrs[ATTR]["loaded"]==len(selected)
    assert not ds.data.attrs["r235_hf1_quality"]["retained"]
    assert ds.data.index.day.tolist()==[28,29,1]
    for code,f in fs.items():
        spec=d.spec(code);assert f.unit==spec.target and f.statistic==spec.statistic
        assert pd.isna(f.values.iloc[-1])
        x=project(f);policy=admission(f,x)
        if f.statistic=="category":
            assert f.values.iloc[:2].tolist()==["0","1"]
            assert policy.charts==("Category time series","Category frequency")
            assert not policy.heatmap_dimensions()
            fig=categorical_figure(x,f,"Category frequency",("Code","Count"))
            assert sum(fig.data[0].y)==2
            cov=next(c for c in ds.data.attrs[ATTR]["fields"] if c["code"]==code)
            assert cov["numeric"]==0 and cov["native_text"]==2
        else:
            assert policy.heatmap_dimensions()==("Year",)
            assert "Histogram" in policy.charts and policy.periods==(("Native","Monthly","Annual") if f.statistic in ("mean","provider_mean","min","max","sum") and "direction" not in f.quantity else ("Native",))
            assert f.values.iloc[1]==pytest.approx(2*spec.factor)
        with pytest.raises(ValueError):science.exact_hourly(f)
        assert len(normalized_export(x,f))>0

def test_independent_union_qc_and_duplicate_source_codes():
    md,_=fixture(KEY);a=archive("kl");b=archive("more_precip");c=archive("water_equiv")
    adapter=DWDProviderAdapter(catalogue_loader=lambda _:(md,(a,b,c)),calendar_get=lambda u:sample(u.split("://")[1]))
    selected=("RSK","RSKF","more_precip:SH_TAG","water_equiv:SH_TAG")
    ds=load_dataset(adapter,KEY,"00044",selected,DAY,LAST,quality_flags=("more_precip:QN_6",))
    assert ds.data.columns.is_unique
    assert "more_precip:QN_6" in ds.data and "water_equiv:QN_6" not in ds.data and "QN_4" not in ds.data
    fs,refused=science.fields(ds)
    assert len(fs)==4 and not refused
    assert fs["RSKF"].statistic=="category"
    assert fs["more_precip:SH_TAG"].quantity!=fs["water_equiv:SH_TAG"].quantity

def test_outside_product_does_not_discard_available_data():
    md,_=fixture(KEY);a=archive("soil_temperature");b=archive("water_equiv",date(2000,1,1),date(2001,12,31))
    adapter=DWDProviderAdapter(catalogue_loader=lambda _:(md,(a,b)),calendar_get=lambda u:sample("soil_temperature") if u==a.url else pytest.fail("outside archive fetched"))
    station=StationKey(KEY,"00044")
    rows=dwd_rows(KEY,{v.native_id:v for v in adapter.variables(station)})
    avail=dwd_availability(adapter,station,rows,DAY,LAST)
    assert avail["water_equiv:WASH_6"].status=="outside"
    ds=load_dataset(adapter,KEY,"00044",("soil_temperature:V_TE002M","water_equiv:WASH_6"),DAY,LAST)
    assert ds.data["water_equiv:WASH_6"].isna().all()
    assert ds.data.attrs[ATTR]["fields"][1]["status"]=="not_returned"

def test_no_wrong_station_or_missing_schema_admission():
    a=archive("soil_temperature",sid="00045")
    with pytest.raises(ValueError,match="station identity"):
        d.read_archive(a,sample("soil_temperature"),("V_TE002M",),DAY,date(2024,3,2))
    with pytest.raises(ValueError,match="columns missing"):
        d.read_archive(archive("soil_temperature"),sample("soil_temperature",("V_TE002M",)),("V_TE005M",),DAY,date(2024,3,2))

def test_ground_depth_order():
    md,_=fixture(KEY);a=archive("soil_temperature")
    adapter=DWDProviderAdapter(catalogue_loader=lambda _:(md,(a,)))
    rows=dwd_rows(KEY,{v.native_id:v for v in adapter.variables(StationKey(KEY,"00044"))})
    assert [r.code.split(":")[1] for r in ordered(reversed(rows))]==["V_TE002M","V_TE005M","V_TE010M","V_TE020M","V_TE050M"]
