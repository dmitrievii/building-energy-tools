"""Deterministic residual evidence and cache choice regression."""
from datetime import datetime,timezone
from io import BytesIO
from zipfile import ZipFile
from types import SimpleNamespace
import pandas as pd
from epw_climate_analyzer import measured_startup as store
from epw_climate_analyzer.byte_cache import pool,MIB
from scripts.r242q1_witness import candidate_windows,diverse_archives
from test_r236_startup import fixture

def test_raw_witness_skips_missing_and_retains_actual_date():
    archive=SimpleNamespace(start=pd.Timestamp("2020-01-01",tz="UTC"),
        end=pd.Timestamp("2020-12-31",tz="UTC"),station_id="00044")
    raw=BytesIO()
    with ZipFile(raw,"w") as z:
        z.writestr("produkt_test.txt","STATIONS_ID;MESS_DATUM;LS_10;TX5_10;eor\n"
            "44;202001010000;-999;-999;eor\n"
            "44;202008151210;0;-999;eor\n"
            "44;202011191210;-999;-4;eor\n")
    found=candidate_windows(archive,raw.getvalue(),("LS_10","TX5_10"))
    assert str(found["LS_10"][0])=="2020-08-14"
    assert str(found["TX5_10"][1])=="2020-11-20"

def test_diverse_archives_bounded():
    items=[SimpleNamespace(station_id=str(i),end=pd.Timestamp("2020-01-01",tz="UTC")) for i in range(50)]
    result=diverse_archives(items,12)
    assert len(result)==12 and len({a.station_id for a in result})==12

def test_partial_persistent_does_not_evict_complete_seed_index(tmp_path,monkeypatch):
    partial=tmp_path/"partial.sqlite"
    store.write_snapshot(partial,fixture(),require_complete=False)
    monkeypatch.setattr(store,"path",lambda:partial)
    monkeypatch.setattr(store,"request_refresh",lambda:False)
    cache=pool("r236_public_catalogue_index",16*MIB,1);cache.clear()
    try:
        a,first=store.get_browser_index()
        b,second=store.get_browser_index()
        assert first["source"]=="bundled"
        assert a is b and second["index_cache"]["hit"]
        assert first["index_cache"]["builds"]==second["index_cache"]["builds"]
    finally:cache.clear()


def test_hourly_witness_does_not_stop_on_old_unqualified_clock():
    archive=SimpleNamespace(start=pd.Timestamp("1990-01-01",tz="UTC"),
        end=pd.Timestamp("2024-12-31",tz="UTC"),station_id="00044",minutes=60)
    raw=BytesIO()
    with ZipFile(raw,"w") as z:
        z.writestr("produkt_test.txt","STATIONS_ID;MESS_DATUM;V_TE002;eor\n"
            "44;1990010100;12;eor\n"
            "44;2024010100;3;eor\n")
    d={}
    got=candidate_windows(archive,raw.getvalue(),("V_TE002",),diagnostics=d)
    assert str(got["V_TE002"][0])=="2023-12-31"
    assert d["V_TE002"]=={"raw_nonmissing":2,"clock_admitted":1,"clock_refused":1}
