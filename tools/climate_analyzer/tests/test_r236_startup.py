"""R2.36 disk persistence, typed records, provider lazy read and refresh admission."""
from datetime import date
import threading
import time
import pandas as pd
import pytest
from epw_climate_analyzer import measured_startup as s
from epw_climate_analyzer import measured_integration as at
from epw_climate_analyzer.dwd import Archive

def fixture():
    a=pd.DataFrame(dict(station_id=["001"],name=["Station"],latitude=[47.],longitude=[15.],
                        available_resolutions=[("hourly",)],valid_from=["2000-01-01"]))
    d=a.copy();d["metadata_end"]=pd.to_datetime(["2024-01-01"])
    dkey=next(k for k in s.de.COLLECTIONS if k.resolution.value=="hourly")
    akey=next(k for k in at.AT_KEYS if k.resolution.value=="hourly")
    archive=Archive("air_temperature","001",pd.Timestamp("2000-01-01"),pd.Timestamp("2024-01-01"),"https://example.invalid",60)
    return dict(catalogues={"geosphere":a,"dwd":d},at_meta={akey:{"stations":[{"id":"001"}]}},
                de_meta={dkey:(d,(archive,))},ch_bundles={},errors={"fixture":"partial"},build_seconds=0.)

def test_index_is_independent_and_details_roundtrip(tmp_path):
    p=tmp_path/"catalogue.sqlite";x=fixture()
    s.write_snapshot(p,x,require_complete=False)
    snap=s.read_index(p)
    assert snap["at_meta"]==snap["de_meta"]=={}
    assert set(snap["measured"].station_group_id)=={"geosphere:001","dwd:001"}
    assert snap["catalogues"]["geosphere"].iloc[0].available_resolutions==("hourly",)
    d=s.read_details(snap,"dwd")
    assert d["at_meta"]=={} and d["ch_bundles"]=={}
    key=next(iter(x["de_meta"]))
    pd.testing.assert_frame_equal(d["de_meta"][key][0],x["de_meta"][key][0],check_index_type=False)
    assert d["de_meta"][key][1]==x["de_meta"][key][1]
    assert s.read_details(snap,"geosphere")["at_meta"]==x["at_meta"]

def test_bad_refresh_does_not_replace_seed(tmp_path):
    p=tmp_path/"catalogue.sqlite";x=fixture()
    s.write_snapshot(p,x,require_complete=False);before=p.read_bytes()
    with pytest.raises(ValueError,match="Incomplete"):s.write_snapshot(p,x)
    assert p.read_bytes()==before

def test_generation_and_checksum_are_enforced(tmp_path):
    import sqlite3
    p=tmp_path/"catalogue.sqlite";x=fixture()
    s.write_snapshot(p,x,require_complete=False)
    snap=s.read_index(p)
    x["at_meta"][next(iter(x["at_meta"]))]["stations"][0]["id"]="002"
    s.write_snapshot(p,x,require_complete=False)
    with pytest.raises(ValueError,match="updated"):s.read_details(snap,"geosphere")
    with sqlite3.connect(p) as db:db.execute("UPDATE records SET digest='bad' WHERE name='catalogue'")
    with pytest.raises(ValueError,match="Manifest"):s.read_index(p)

def test_refresh_is_single_flight_and_nonblocking(tmp_path,monkeypatch):
    entered=threading.Event();release=threading.Event()
    def loader():
        entered.set();assert release.wait(5);return fixture()
    monkeypatch.setattr(s,"_last_attempt",0.)
    monkeypatch.setattr(s,"_future",None)
    monkeypatch.setattr(s,"seed_path",lambda:tmp_path/"absent")
    p=tmp_path/"catalogue.sqlite"
    began=time.perf_counter()
    assert s.request_refresh(p,loader)
    assert time.perf_counter()-began<.5
    try:
        assert entered.wait(2)
        assert not s.request_refresh(p,loader)
        assert not p.exists()
    finally:release.set()
    s._future.result(timeout=10)
    assert len(s.read_index(p)["measured"])==2

def test_codec_rejects_unknown_objects():
    with pytest.raises(ValueError):s._encode(object())
    with pytest.raises(ValueError):s._decode({"@":"arbitrary","v":{}})
