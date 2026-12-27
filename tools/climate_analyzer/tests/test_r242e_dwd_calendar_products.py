"""R2.42E deterministic native period, registry, binding and product identity checks."""
from datetime import date
import pandas as pd
import pytest
from epw_climate_analyzer import dwd_calendar_products as c, dwd_calendar as kl
from epw_climate_analyzer.dwd_provider import DWDProviderAdapter,COLLECTIONS
from epw_climate_analyzer.dwd_universal_ui import load_dataset
from epw_climate_analyzer.provider_contract import StationKey
from epw_climate_analyzer.measured_parameter_order import dwd_availability, ordered
from epw_climate_analyzer.measured_variable_table import dwd_rows
from epw_climate_analyzer.measured_science import fields,exact_hourly
from epw_climate_analyzer.measured_canonical import project,admission,normalized_export
from epw_climate_analyzer.climate_model import aggregation_semantics_for
from epw_climate_analyzer.observation_coverage import ATTR
from epw_climate_analyzer import measured_startup as store
from test_r234d_provider import fixture,zipped

KEYS=COLLECTIONS[3:]
def archive(res,p,start=date(2020,1,1),stop=date(2025,12,31),sid="00044"):
    return kl.Archive(res,sid,start,stop,"fixture://"+p,p)
def specs(res,p):
    return kl.FIELDS[res] if p=="kl" else c.FIELDS[res][p]
def payload(res,p,selected=None,sid="44",first=2,second=-999):
    selected=tuple(selected or specs(res,p))
    fs=specs(res,p);qn=fs[selected[0]].quality_group
    dates=(("20240201","20240229"),("20240301","20240331")) if res=="monthly" else (("20230101","20231231"),("20240101","20241231"))
    rows=[[sid,*ds,"10",*[str(v) for _ in selected],"eor"] for ds,v in zip(dates,(first,second))]
    return zipped(";".join(["STATIONS_ID","MESS_DATUM_BEGINN","MESS_DATUM_ENDE",qn,*selected,"eor"])+"\n"+"\n".join(";".join(row) for row in rows)+"\n")

def test_registry():
    assert len(c.PRODUCTS)==5
    for res in c.RESOLUTIONS:
        assert len(kl.FIELDS[res])+sum(map(len,c.FIELDS[res].values()))==36
        assert [len(c.FIELDS[res][p]) for p in c.PRODUCTS[1:]]==[5,8,4,8]
        assert all(f.unit=="d" and f.statistic=="sum" for p in ("climate_indices","precipitation_indices","weather_phenomena") for f in c.FIELDS[res][p].values())

@pytest.mark.parametrize("key",KEYS)
@pytest.mark.parametrize("p",c.PRODUCTS)
def test_archive_catalogue_names(key,p):
    res=key.resolution.value;md,_=fixture(key)
    name=c.prefix(res,p)+"_00044_20200101_20251231_hist.zip"
    a=c.parse_index(res,p,f'<a href="{name}">ZIP</a>',md)[0]
    assert a.product==p and a.resolution==res and a.station_id=="00044"
    assert a.url==c.directory(res,p)+name
    assert store._decode(store._encode(a))==a
    with pytest.raises(ValueError):
        c.parse_index(res,p,f'<a href="{name.replace("00044","00045")}">ZIP</a>',md)

@pytest.mark.parametrize("key",KEYS)
@pytest.mark.parametrize("p",c.PRODUCTS[1:])
def test_native_product_chart_and_coverage(key,p):
    res=key.resolution.value;md,_=fixture(key);a=archive(res,p)
    adapter=DWDProviderAdapter(catalogue_loader=lambda _:(md,(a,)),calendar_get=lambda _:payload(res,p))
    selected=tuple(v.native_id for v in adapter.variables(StationKey(key,"00044")))
    assert selected==tuple(c.variable_id(p,x) for x in specs(res,p))
    ds=load_dataset(adapter,key,"00044",selected,date(2023,1,1),date(2024,12,31))
    fs,refused=fields(ds)
    assert not refused and set(fs)==set(selected)
    assert len(ds.data)==2 and ds.data.attrs[ATTR]["loaded"]==len(selected)
    assert not ds.data.attrs["r235_hf1_quality"]["retained"]
    assert ds.data.attrs["canonical_native_resolution"]==res
    for code,f in fs.items():
        spec=c.spec(res,code)
        assert f.unit==spec.unit and f.statistic==spec.statistic
        assert f.values.iloc[0]==2 and pd.isna(f.values.iloc[1])
        x=project(f);policy=admission(f,x)
        assert "Histogram" in policy.charts and "Duration curve" in policy.charts
        assert policy.periods==(("Native","Annual") if res=="monthly" and f.statistic in ("mean","provider_mean","min","max","sum") and "direction" not in f.quantity else ("Native",))
        assert ("Heat map" in policy.charts)==(res=="monthly")
        if res=="monthly":
            assert policy.heatmap_dimensions()==("Year",)
            assert policy.heatmap_statistics(f.quantity,"Month","Year")==("Mean",)
        else:
            assert not policy.heatmap_dimensions()
        if spec.statistic=="sum":assert aggregation_semantics_for(f.quantity)=="sum"
        with pytest.raises(ValueError):exact_hourly(f)
        assert len(normalized_export(x,f))>0

@pytest.mark.parametrize("key",KEYS)
def test_independent_product_qc_dates_and_duplicate_precipitation(key):
    res=key.resolution.value;md,_=fixture(key);a=archive(res,"kl");b=archive(res,"more_precip")
    raw="MO_RR" if res=="monthly" else "JA_RR"
    adapter=DWDProviderAdapter(catalogue_loader=lambda _:(md,(a,b)),
        calendar_get=lambda u:payload(res,u.split("://")[1],(raw,),first=2 if u==a.url else 3))
    selected=(raw,"more_precip:"+raw)
    ds=load_dataset(adapter,key,"00044",selected,date(2023,1,1),date(2024,12,31),
                    quality_flags=("more_precip:QN_6",))
    assert ds.data.columns.is_unique
    assert ds.data[raw].iloc[0]==2 and ds.data[selected[1]].iloc[0]==3
    assert "more_precip:QN_6" in ds.data and "QN_6" not in ds.data
    assert "more_precip:MESS_DATUM_BEGINN" in ds.data and "MESS_DATUM_BEGINN" in ds.data
    fs,refused=fields(ds);assert len(fs)==2 and not refused
    assert fs[raw].quantity!=fs[selected[1]].quantity

def test_outside_archive_and_invalid_counts():
    key=COLLECTIONS[3];res="monthly";md,_=fixture(key)
    a=archive(res,"climate_indices");b=archive(res,"weather_phenomena",date(2000,1,1),date(2001,12,31))
    adapter=DWDProviderAdapter(catalogue_loader=lambda _:(md,(a,b)),calendar_get=lambda u:payload(res,"climate_indices") if u==a.url else pytest.fail("outside archive fetched"))
    station=StationKey(key,"00044")
    rows=dwd_rows(key,{v.native_id:v for v in adapter.variables(station)})
    first,last=date(2024,2,1),date(2024,3,31)
    avail=dwd_availability(adapter,station,rows,first,last)
    assert avail["weather_phenomena:MO_NEBEL"].status=="outside"
    ds=load_dataset(adapter,key,"00044",("climate_indices:MO_FROSTTAGE","weather_phenomena:MO_NEBEL"),first,last)
    assert ds.data["weather_phenomena:MO_NEBEL"].isna().all()
    assert ds.data.attrs[ATTR]["fields"][1]["status"]=="not_returned"
    counts=[r.code for r in ordered(rows) if r.code.startswith("climate_indices:")]
    assert len(counts)==5
    with pytest.raises(ValueError,match="Invalid published count"):
        c.read_archive(a,payload(res,"climate_indices",first=30),("MO_FROSTTAGE",),first,date(2024,4,1))
    with pytest.raises(ValueError,match="station identity"):
        c.read_archive(a,payload(res,"climate_indices",sid="45"),("MO_FROSTTAGE",),first,date(2024,4,1))
