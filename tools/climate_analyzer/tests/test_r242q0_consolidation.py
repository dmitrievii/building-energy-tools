"""Integrated product identity and catalogue completeness gates."""
from epw_climate_analyzer import measured_startup as store
from epw_climate_analyzer import dwd,dwd_daily,dwd_calendar_products as cal
from epw_climate_analyzer import dwd_calendar as kl
from epw_climate_analyzer import measured_science as science
from scripts.r242f_analytical_census import dwd_rows

def test_full_product_resolution_census():
    assert len(dwd.products_for(10))==6
    assert len(dwd.products_for(60))==15
    assert len(dwd_daily.PRODUCTS)==7
    assert len(cal.PRODUCTS)==5
    rows=dwd_rows()
    expected={"10min":22,"hourly":57,"daily":44,"monthly":36,"annual":36}
    assert {r:sum(x["source_resolution"]==r for x in rows) for r in expected}==expected
    assert all(x["status"]!="not_admitted" and x["charts"] for x in rows)
    assert len({(x["source_resolution"],x["source_code"]) for x in rows})==195

def test_catalogue_manifest_gaps_are_per_provider_and_resolution():
    snapshot={"providers":{"geosphere":None,"dwd":None},"catalogues":{"dwd":None},
        "manifest":{"dwd_10min_products":list(dwd.products_for(10)),
          "dwd_hourly_products":list(dwd.products_for(60)),
          "dwd_daily_products":list(dwd_daily.PRODUCTS),
          "dwd_calendar_products":{"monthly":list(cal.PRODUCTS),"annual":list(cal.PRODUCTS)}}}
    assert store.catalogue_gaps(snapshot)=={"providers":["geosphere"]}
    snapshot["catalogues"]["geosphere"]=None
    assert not store.catalogue_gaps(snapshot)
    snapshot["manifest"]["dwd_calendar_products"].pop("annual")
    assert set(store.catalogue_gaps(snapshot)["dwd/annual"])==set(cal.PRODUCTS)
