"""R2.35 integrated catalogue/request contract; fixtures never imply live admission."""
import pandas as pd
import pytest
from epw_climate_analyzer import measured_integration as i
from epw_climate_analyzer.measured_catalogue import build_measured_catalogue,resolve_measured_station,filter_measured_catalogue
from epw_climate_analyzer.temporal_contract import Resolution

def rows(sid,name):
    return pd.DataFrame([dict(station_id=sid,name=name,latitude=47.,longitude=9.)])

def test_integrated_provider_identities_and_failure_isolation():
    swiss_keys=i.swiss.provider_specs()
    assert len(i.provider_specs())==8
    cats,providers,at,de,bundles,errors=i.browser_catalogues(
        at_loader=lambda:(rows("105","AT"),"AT-adapter",{}),
        de_loader=lambda:(rows("00044","DE"),"DE-adapter",{}),
        swiss_loader=lambda:({k:rows("BER",k) for k in swiss_keys},
                            {k:k for k in swiss_keys},{}))
    combined=build_measured_catalogue(cats,providers=providers)
    assert len(combined)==8 and combined.station_group_id.is_unique
    assert set(combined.country)=={"AUT","DEU","CHE"}
    for row in combined.itertuples():
        assert resolve_measured_station(combined,row.station_group_id,providers=providers)==(row.provider,row.station_id)
    assert len(filter_measured_catalogue(combined,None,("CHE",),()))==6
    with pytest.raises(ValueError):
        resolve_measured_station(combined,"BER",providers=providers)
    def failed():raise ValueError("Fixture unavailable")
    cats,_,_,_,_,errors=i.browser_catalogues(at_loader=failed,
        de_loader=lambda:(rows("00044","DE"),"DE-adapter",{}),
        swiss_loader=lambda:({}, {}, {}))
    assert set(cats)=={"dwd"} and "GeoSphere" in errors

@pytest.mark.parametrize("resolution,first,last,start,stop",[
    (Resolution.TEN_MINUTE,"2024-02-29","2024-02-29","2024-02-29","2024-03-01"),
    (Resolution.HOURLY,"2024-02-29","2024-02-29","2024-02-29","2024-03-01"),
    (Resolution.DAILY,"2024-02-29","2024-02-29","2024-02-29","2024-03-01"),
    (Resolution.MONTHLY,"2024-02-15","2024-03-02","2024-02-01","2024-04-01"),
    (Resolution.ANNUAL,"2024-02-15","2024-03-02","2024-01-01","2025-01-01")])
def test_native_request_calendar(resolution,first,last,start,stop):
    key=next(k for k in i.AT_KEYS if k.resolution==resolution)
    assert i.resolve_dates(key,pd.Timestamp(first).date(),pd.Timestamp(last).date())==(pd.Timestamp(start,tz="UTC"),pd.Timestamp(stop,tz="UTC"))

def test_geosphere_catalogue_union_preserves_resource_specific_ids():
    def meta(key):
        sid="105" if key.resolution!=Resolution.ANNUAL else "007"
        return {"stations":[{"id":sid,"name":"Fixture station","lat":47.1,"lon":15.4,
            "valid_from":"1990-01-01","valid_to":"2024-12-31","has_global_radiation":True}],
            "parameters":[{"name":"tl","long_name":"Air temperature","unit":"°C"}]}
    rows,adapter,errors=i.at_catalogue(meta)
    assert not errors and set(rows.station_id)=={"105","007"}
    assert len(i.at_keys(adapter,"105"))==4
    assert tuple(k.resolution for k in i.at_keys(adapter,"007"))==(Resolution.ANNUAL,)
