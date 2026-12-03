"""R2.34D: actual legacy numerical builder parity and native KL provider binding."""
from datetime import datetime, timezone
from io import BytesIO
import os
from zipfile import ZipFile

import pandas as pd
import pytest

from epw_climate_analyzer import dwd as legacy, dwd_calendar as kl
from epw_climate_analyzer.dwd_provider import DWDProviderAdapter, COLLECTIONS, FIXED
from epw_climate_analyzer.provider_contract import ProviderRegistry, StationKey, ObservationRequest, Evidence
from epw_climate_analyzer.temporal_contract import Resolution

UTC=timezone.utc

def zipped(text):
    stream=BytesIO()
    with ZipFile(stream,"w") as z:
        z.writestr("produkt_fixture.txt",text)
    return stream.getvalue()

def bounds(a,b):
    return datetime.fromisoformat(a).replace(tzinfo=UTC),datetime.fromisoformat(b).replace(tzinfo=UTC)

def fixture(key):
    station={"station_id":"00044","name":"Fixture station","state":"Fixture",
             "latitude":52.1,"longitude":9.2,"elevation_m":40.,
             "metadata_start":"20200101","metadata_end":"20251231"}
    if key.resolution in FIXED:
        minutes=FIXED[key.resolution]
        prefix="10minutenwerte" if minutes==10 else "stundenwerte"
        files=legacy.parse_archive_index("air_temperature",
            f'<a href="{prefix}_TU_00044_20200101_20251231_hist.zip">archive</a>',minutes)
    else:
        r=key.resolution.value
        files=kl.parse_index(r,f'<a href="{kl.NAMES[r][0]}_KL_00044_20200101_20251231_hist.zip">archive</a>')
    return pd.DataFrame([station]),files

def test_registered_collections_not_admitted():
    adapter=DWDProviderAdapter(catalogue_loader=fixture)
    registry=ProviderRegistry()
    registry.register(adapter)
    assert len(registry.collections(admitted_only=False))==5
    assert registry.collections()==()
    a,b=bounds("2024-01-01","2024-01-02")
    req=ObservationRequest(StationKey(COLLECTIONS[2],"00044"),("TMK",),a,b)
    with pytest.raises(PermissionError):
        registry.fetch_bound(req)
    assert all(c.evidence in (Evidence.RESOURCE,Evidence.ARCHIVE) for c in adapter.coverage(req.station))
    assert all(c.fraction is None for c in adapter.coverage(req.station))

@pytest.mark.parametrize("key",COLLECTIONS[:2])
def test_existing_fixed_cadence_frame_exact_parity(key):
    minutes=FIXED[key.resolution]
    rows,files=fixture(key)
    if minutes==10:
        field="TT_10"
        body="STATIONS_ID;MESS_DATUM;QN;TT_10;eor\n44;202401010000;10;12;eor\n44;202401010010;10;13;eor\n"
    else:
        field="TT_TU"
        body="STATIONS_ID;MESS_DATUM;QN_9;TT_TU;eor\n44;2024010100;10;12;eor\n44;2024010101;10;13;eor\n"
    payload=zipped(body)
    get=lambda url:payload
    adapter=DWDProviderAdapter(catalogue_loader=fixture,fixed_get=get)
    reg=ProviderRegistry()
    reg.register(adapter)
    reg.admit(key)
    a,b=bounds("2024-01-01","2024-01-02")
    req=ObservationRequest(StationKey(key,"00044"),("air_temperature:"+field,),a,b)
    bound=reg.fetch_bound(req)
    original=legacy.fetch_station_dataset(rows.iloc[0].to_dict(),files,pd.Timestamp(a),
        pd.Timestamp(b)-pd.Timedelta(minutes=1),("dry_bulb_temperature_c",),get=get,minutes=minutes)
    pd.testing.assert_frame_equal(bound.dataset.data,original.data,check_exact=True)
    assert bound.dataset.data.attrs==original.data.attrs
    assert bound.dataset.temporal==original.temporal
    assert bound.dataset.location==original.location
    assert bound.fields[0].output_column=="dry_bulb_temperature_c"
    assert not bound.measurement_bounds_known

@pytest.mark.parametrize("key,field,dates",[
    (COLLECTIONS[2],"TMK","MESS_DATUM;QN_4;TMK;eor\n44;20240101;10;12;eor\n"),
    (COLLECTIONS[3],"MO_TT","MESS_DATUM_BEGINN;MESS_DATUM_ENDE;QN_4;MO_TT;eor\n44;20240101;20240131;10;12;eor\n"),
    (COLLECTIONS[4],"JA_TT","MESS_DATUM_BEGINN;MESS_DATUM_ENDE;QN_4;JA_TT;eor\n44;20240101;20241231;10;12;eor\n"),
])
def test_calendar_bound_dataset_identity(key,field,dates):
    payload=zipped("STATIONS_ID;"+dates)
    adapter=DWDProviderAdapter(catalogue_loader=fixture,calendar_get=lambda _:payload)
    reg=ProviderRegistry()
    reg.register(adapter)
    reg.admit(key)
    a,b=bounds("2024-01-01","2025-01-01")
    req=ObservationRequest(StationKey(key,"00044"),(field,),a,b)
    bound=reg.fetch_bound(req)
    data=bound.dataset.data
    assert data[field].tolist()==[12.]
    assert data.QN_4.tolist()==[10.]
    assert data.attrs["native_calendar_capability_only"] is True
    assert data.attrs["native_parameter_metadata"][field]["aggregation_admitted"] is False
    assert bound.fields[0].variable.canonical_id is None
    assert "original provider reference labels retained" in bound.reference_label_origin
    assert adapter.estimate_records(req)=={
        Resolution.DAILY:366,Resolution.MONTHLY:12,Resolution.ANNUAL:1}[key.resolution]
    assert bound.calendar_label_bounds(data.index[0])[0]==a

@pytest.mark.skipif(os.environ.get("IGE_R234D_LIVE")!="1",reason="Explicit live qualification only")
@pytest.mark.parametrize("key",COLLECTIONS[2:])
def test_live_kl_schema_and_values(key):
    """Actual historical archive from documented station 00044; no invented fallback."""
    adapter=DWDProviderAdapter()
    station=StationKey(key,"00044")
    assert any(s.key==station for s in adapter.stations(key))
    variables=tuple(v.native_id for v in adapter.variables(station))
    a,b=bounds("2024-01-01","2025-01-01")
    req=ObservationRequest(station,variables,a,b)
    captured={}
    real_get=adapter._calendar_get
    def capture(url):
        payload=real_get(url)
        captured[url]=payload
        return payload
    adapter._calendar_get=capture
    bound=adapter.fetch_bound(req)
    data=bound.dataset.data
    assert len(data)<=adapter.estimate_records(req)
    assert data.attrs["dwd_archive_receipts"]
    assert any(c.startswith("QN") for c in data)
    # Independent tabular replay of the captured provider bytes.
    for receipt in data.attrs["dwd_archive_receipts"]:
        with ZipFile(BytesIO(captured[receipt["url"]])) as z:
            raw=pd.read_csv(z.open(receipt["product_member"]),sep=";",dtype=str,encoding="latin-1")
        raw.columns=raw.columns.str.strip()
        source_date="MESS_DATUM" if key.resolution==Resolution.DAILY else "MESS_DATUM_BEGINN"
        for _,record in data.iterrows():
            original=raw.loc[raw[source_date].str.strip().eq(record[source_date])]
            if original.empty:
                continue
            assert len(original)==1
            for field in variables:
                actual=pd.to_numeric(original.iloc[0][field],errors="coerce")
                if pd.isna(actual) or actual==-999:
                    assert pd.isna(record[field])
                else:
                    assert record[field]==actual
    print("R234D LIVE",key.collection,len(data),data.attrs["dwd_archive_receipts"])
