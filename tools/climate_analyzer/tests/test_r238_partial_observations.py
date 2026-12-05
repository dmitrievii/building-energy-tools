"""R2.38: partial observation admission; official-schema synthetic archives."""
from datetime import date
from dataclasses import replace
import numpy as np
import pandas as pd
import pytest
from epw_climate_analyzer.observation_coverage import ATTR,attach,expected_labels
from epw_climate_analyzer import dwd as dw, dwd_universal_ui as de, meteoswiss_ui as ch
from epw_climate_analyzer.dwd_provider import DWDProviderAdapter,COLLECTIONS,FIXED
from epw_climate_analyzer.meteoswiss_registry import reconcile_dictionary
from epw_climate_analyzer.meteoswiss_networks import NETWORKS,item_assets
from test_r234d_provider import fixture as dwd_fixture,zipped
from test_r233c3_measured_browser import fixture as swiss_fixture

@pytest.mark.parametrize("r,n",[("10min",52704),("hourly",8784),("daily",366),("monthly",12),("annual",1)])
def test_full_leap_year_denominator(r,n):
    assert expected_labels(r,pd.Timestamp("2024-01-01",tz="UTC"),pd.Timestamp("2025-01-01",tz="UTC"))==n

def test_independent_union_nan_zero_qc_and_request_denominator():
    start=pd.Timestamp("2024-01-01",tz="UTC")
    idx=pd.DatetimeIndex([start,start+pd.Timedelta(hours=2),start+pd.Timedelta(hours=3)])
    f=pd.DataFrame({"a":[1,np.nan,2],"b":[np.nan,0,np.nan],"c":[np.nan]*3,"flag":[10]*3},index=idx)
    old=f.copy()
    receipt=attach(f,[("a","a"),("b","b"),("c","c")],"hourly",start,start+pd.Timedelta(hours=6))
    assert receipt["loaded"]==2
    assert [r["numeric"] for r in receipt["fields"]]==[2,1,0]
    assert [r["expected"] for r in receipt["fields"]]==[6,6,6]
    assert receipt["fields"][2]["status"]=="no_data"
    pd.testing.assert_frame_equal(f,old)
    with pytest.raises(ValueError,match="No observations"):
        attach(f,[("c","c")],"hourly",start,start+pd.Timedelta(hours=6))

@pytest.mark.parametrize("key",COLLECTIONS)
def test_dwd_partial_request_all_five_native_resolutions(key):
    r=key.resolution.value
    if r in ("10min","hourly"):
        h=r=="hourly"
        a,b=("TT_TU","RF_TU") if h else ("TT_10","RF_10")
        labels=["2024010100","2024010101"] if h else ["202401010000","202401010010"]
        payload=zipped(f"STATIONS_ID;MESS_DATUM;QN;{a};{b};eor\n44;{labels[0]};10;12;-999;eor\n44;{labels[1]};10;13;-999;eor\n")
        codes=("air_temperature:"+a,"air_temperature:"+b)
        adapter=DWDProviderAdapter(catalogue_loader=dwd_fixture,fixed_get=lambda _:payload)
        output=("dry_bulb_temperature_c","relative_humidity_pct")
    else:
        a,b,labels={"daily":("TMK","UPM","MESS_DATUM;QN_4;{a};{b};eor\n44;20240101;10;12;-999;eor\n"),
                   "monthly":("MO_TT","MO_RR","MESS_DATUM_BEGINN;MESS_DATUM_ENDE;QN_4;{a};{b};eor\n44;20240101;20240131;10;12;-999;eor\n"),
                   "annual":("JA_TT","JA_RR","MESS_DATUM_BEGINN;MESS_DATUM_ENDE;QN_4;{a};{b};eor\n44;20240101;20241231;10;12;-999;eor\n")}[r]
        payload=zipped("STATIONS_ID;"+labels.format(a=a,b=b))
        codes=output=(a,b)
        adapter=DWDProviderAdapter(catalogue_loader=dwd_fixture,calendar_get=lambda _:payload)
    ds=de.load_dataset(adapter,key,"00044",codes,date(2024,1,1),date(2024,12,31))
    assert ds.data[output[0]].iloc[0]==12
    assert ds.data[output[1]].isna().all()
    report=ds.data.attrs[ATTR]
    assert report["loaded"]==1 and report["requested"]==2
    assert report["fields"][1]["numeric"]==0 and report["fields"][1]["status"]=="no_data"
    with pytest.raises(ValueError,match="No .*observations"):
        de.load_dataset(adapter,key,"00044",(codes[1],),date(2024,1,1),date(2024,12,31))

@pytest.mark.parametrize("key",COLLECTIONS[:2])
def test_dwd_product_outside_interval_does_not_discard_temperature(key):
    rows,files=dwd_fixture(key)
    minutes=FIXED[key.resolution]
    wind=replace(files[0],product="wind",start=pd.Timestamp("2020-01-01",tz="UTC"),end=pd.Timestamp("2020-12-31",tz="UTC"),url="fixture://wind")
    a="TT_TU" if minutes==60 else "TT_10"
    stamp="2024010100" if minutes==60 else "202401010000"
    payload=zipped(f"STATIONS_ID;MESS_DATUM;QN;{a};eor\n44;{stamp};10;12;eor\n")
    calls=[]
    def get(url):
        calls.append(url)
        assert url!="fixture://wind"
        return payload
    adapter=DWDProviderAdapter(catalogue_loader=lambda _:(rows,(*files,wind)),fixed_get=get)
    code="wind:F" if minutes==60 else "wind:FF_10"
    ds=de.load_dataset(adapter,key,"00044",("air_temperature:"+a,code),date(2024,1,1),date(2024,1,1))
    assert ds.data["wind_speed_m_s"].isna().all() and len(calls)==1
    assert ds.data.attrs[ATTR]["fields"][1]["status"]=="not_returned"
    assert ds.data["dry_bulb_temperature_c"].tolist()==[12.]

@pytest.mark.parametrize("minutes",[10,60])
def test_dwd_corrupt_field_and_station_still_fail(minutes):
    key=COLLECTIONS[minutes==60];rows,files=dwd_fixture(key)
    a,b=("TT_TU","RF_TU") if minutes==60 else ("TT_10","RF_10")
    stamp="2024010100" if minutes==60 else "202401010000"
    start=pd.Timestamp("2024-01-01",tz="UTC")
    def fetch(body):
        return dw.fetch_station_dataset(rows.iloc[0].to_dict(),files,start,start+pd.Timedelta(hours=1),
            ("dry_bulb_temperature_c","relative_humidity_pct"),get=lambda _:zipped(body),minutes=minutes)
    with pytest.raises(ValueError,match="field missing"):
        fetch(f"STATIONS_ID;MESS_DATUM;QN;{a};eor\n44;{stamp};10;12;eor\n")
    with pytest.raises(ValueError,match="station identity"):
        fetch(f"STATIONS_ID;MESS_DATUM;QN;{a};{b};eor\n45;{stamp};10;12;-999;eor\n")

@pytest.mark.parametrize("r",list("thdmy"))
@pytest.mark.parametrize("omitted",[False,True])
def test_meteoswiss_partial_all_five_resolutions(r,omitted):
    base,_=swiss_fixture()
    suffix="s0" if r=="t" else r+"0"
    codes=("tre200"+suffix,"ure200"+suffix)
    stat="instantaneous" if r=="t" else "mean"
    dic=pd.DataFrame([(codes[0],r,"°C","Air temperature; "+stat),(codes[1],r,"%","Relative humidity; "+stat)],
                     columns=["parameter","granularity","unit","description"])
    n=NETWORKS["smn"];fn=f"{n.slug}_ber_{r}.csv"
    href=f"https://data.geo.admin.ch/{n.collection}/ber/{fn}"
    assets,_=item_assets(n,{"id":"ber","collection":n.collection,"assets":{fn:{"href":href}}})
    base.update(audit=reconcile_dictionary(dic),assets={"BER":assets},
        inventory=pd.DataFrame([("BER",c,"01.01.1900","31.12.2024") for c in codes],
        columns=["station_abbr","parameter_shortname","data_since","data_till"]))
    def fetch(_):
        return (f"station_abbr;reference_timestamp;{codes[0]}"+("" if omitted else ";"+codes[1])+
                "\nBER;01.01.2024 00:00;8"+("" if omitted else ";")+"\n").encode()
    ds=ch.load_dataset(base,"BER",r,"2024-01-01","2024-12-31",codes,fetch=fetch)
    assert ds.data[codes[0]].iloc[0]==8 and ds.data[codes[1]].isna().all()
    assert ds.data.attrs[ATTR]["loaded"]==1
    assert ds.data.attrs[ATTR]["fields"][1]["status"]==("not_returned" if omitted else "no_data")
    with pytest.raises(ValueError,match="No observations"):
        ch.load_dataset(base,"BER",r,"2024-01-01","2024-12-31",(codes[1],),fetch=fetch)

@pytest.mark.parametrize("resolution",["10min","hourly","daily","monthly","annual"])
def test_geosphere_partial_existing_native_builders(resolution):
    from epw_climate_analyzer import geosphere as geo,geosphere_monthly as monthly
    from epw_climate_analyzer.measured_integration import load_at,AT_KEYS
    from epw_climate_analyzer.geosphere_calendar import GeoSphereCalendarAdapter
    from test_r234b_geosphere_binding import metadata
    from test_r234c_native_calendar import meta,response
    from unittest.mock import patch
    key=next(k for k in AT_KEYS if k.resolution.value==resolution)
    saved=dict(geo.GEOSPHERE_RESOURCES)
    try:
        adapter=GeoSphereCalendarAdapter(metadata_loader=lambda *,resource_id,timeout_s:metadata(resource_id),
                                        calendar_metadata_loader=lambda **kwargs:meta())
        adapter.metadata(key)
        start=pd.Timestamp("2024-01-01",tz="UTC")
        if resolution in ("10min","hourly"):
            codes=("tl","p");sid="00044"
            frame=pd.DataFrame({"tl":[10.],"p":[np.nan]},index=pd.DatetimeIndex([start],name="timestamp"))
            ctx=patch.object(geo,"fetch_station_provider_frame",return_value=(frame,("fixture://fixed",)))
        elif resolution=="monthly":
            codes=("tl_mittel","rr");sid="00044"
            frame=pd.DataFrame({"tl_mittel":[10.],"rr":[np.nan]},index=pd.DatetimeIndex([start],name="timestamp"))
            ctx=patch.object(monthly,"fetch_monthly_provider_frame",return_value=(frame,("fixture://monthly",)))
        else:
            codes=("tl_mittel","rr");sid="105"
            ctx=patch.object(geo,"_bounded_get_json",return_value=response(sid,["2024-01-01T00:00+00:00"],{"tl_mittel":[10.],"rr":[None]}))
        with ctx:
            ds=load_at(adapter,key,sid,codes,date(2024,1,1),date(2024,12,31))
            assert ds.data.attrs[ATTR]["loaded"]==1
            assert ds.data.attrs[ATTR]["fields"][1]["numeric"]==0
    finally:
        geo.GEOSPHERE_RESOURCES.clear()
        geo.GEOSPHERE_RESOURCES.update(saved)
