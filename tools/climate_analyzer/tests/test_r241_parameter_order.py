"""R2.41: physical presentation ordering and strict evidence scope."""
from dataclasses import replace
from datetime import date
import pandas as pd
import pytest
from epw_climate_analyzer.measured_parameter_order import ordered,physical_key,windows_status,dwd_availability,swiss_availability,at_availability
from epw_climate_analyzer.measured_variable_table import Row,admitted,at_rows,dwd_rows
from epw_climate_analyzer.dwd_provider import DWDProviderAdapter,COLLECTIONS,FIXED
from epw_climate_analyzer.provider_contract import StationKey
from test_r234d_provider import fixture

def row(code,q="",stat="mean",desc=""):
    return Row(code,"°C",q,stat,desc)

def test_physical_groups_height_depth_and_statistics():
    rows=[row("z","ground_temperature_1_00m_c"),row("a","ground_temperature_0_50m_c"),
          row("b","ground_temperature_0_10m_c"),row("c","ground_temperature_0_05m_c"),
          row("d","ground_temperature_0_20m_c"),row("hi","air_temperature_0_05m_c"),
          row("max","dry_bulb_temperature_max_c","max"),row("min","dry_bulb_temperature_min_c","min"),
          row("mean","dry_bulb_temperature_c"),row("humidity","relative_humidity_pct"),
          row("pressure","atmospheric_station_pressure_pa"),row("wind","wind_speed_m_s")]
    expected=["mean","min","max","hi","c","b","d","a","z","humidity","pressure","wind"]
    assert [r.code for r in ordered(rows)]==expected
    assert [r.code for r in ordered(reversed(rows))]==expected
    assert {r.code for r in ordered(rows)}=={r.code for r in rows}

def test_unknown_native_depth_is_presentation_only():
    rows=[row("a",desc="Bodentemperatur in 100 cm Tiefe"),row("b",desc="Bodentemperatur 20 cm"),
          row("c",desc="Soil temperature at 0.05 m"),row("d",desc="Bodentemperatur 10 cm"),
          row("e",desc="Ground temperature at 10 cm or 20 cm")]
    assert [r.code for r in ordered(rows)]==["c","d","b","a","e"]
    assert all(not r.quantity for r in ordered(rows))

@pytest.mark.parametrize("spans,expected",[
    ([], "unknown"),([("2010-01-01","2011-01-01")],"outside"),
    ([("2024-01-01","2024-06-30"),("2024-07-01","2024-12-31")],"overlap"),
    ([("2024-01-01","2024-06-30"),("2024-07-02","2024-12-31")],"partial"),
    ([("2024-02-01",None)],"partial"),([("2023-01-01",None)],"overlap")])
def test_inclusive_union_not_numeric_coverage(spans,expected):
    assert windows_status(spans,"2024-01-01","2024-12-31","inventory").status==expected

@pytest.mark.parametrize("key",COLLECTIONS)
def test_dwd_station_collection_product_and_period(key):
    station,files=fixture(key)
    old=files[0]
    if key.resolution in FIXED:
        wind=replace(old,product="wind",start=pd.Timestamp("2010-01-01",tz="UTC"),end=pd.Timestamp("2010-12-31",tz="UTC"))
        foreign=replace(wind,station_id="99999",start=pd.Timestamp("2024-01-01",tz="UTC"),end=pd.Timestamp("2024-12-31",tz="UTC"))
        files=(*files,wind,foreign)
    adapter=DWDProviderAdapter(catalogue_loader=lambda _:(station,files))
    sk=StationKey(key,"00044")
    rows=dwd_rows(key,{v.native_id:v for v in adapter.variables(sk)})
    avail=dwd_availability(adapter,sk,rows,date(2024,1,1),date(2024,12,31))
    assert all(a.status==("outside" if c.startswith("wind:") else "overlap") for c,a in avail.items())
    assert all(a.evidence=="archive" for a in avail.values())
    assert set(avail)=={r.code for r in rows}

def test_swiss_no_union_between_fields_and_unknown_remains_selectable():
    rows=[row("a"),row("b"),row("c")]
    windows={"a":[("2020-01-01","2025-12-31")],"b":[("2000-01-01","2010-01-01")]}
    status=swiss_availability(rows,windows,date(2024,1,1),date(2024,12,31))
    assert [status[c].status for c in ("a","b","c")]==["overlap","outside","unknown"]
    eligible=[r for r in rows if status[r.code].status!="outside"]
    assert admitted(eligible,["a","b","c"],[])==(("a","c"),())
