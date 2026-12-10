from pathlib import Path
import pandas as pd
import pytest
from epw_climate_analyzer import source_acquisition as s
from epw_climate_analyzer.measured_memory import request_bytes

URL="https://opendata.dwd.de/climate_environment/CDC/test.zip"

def test_cache_exact_identity_corruption_expiry_and_failure(tmp_path,monkeypatch):
    monkeypatch.setenv("IGE_R247B_SOURCE_CACHE",str(tmp_path))
    calls=[]
    def download():
        calls.append(1)
        return b"PK-public-source"
    with s.source_scope(force=True) as a:
        assert s.source_bytes("dwd",URL,None,100,download)==download()
        assert a["receipt"]["network_requests"]==1
    calls.clear()
    with s.source_scope(force=True) as b:
        assert s.source_bytes("dwd",URL,None,100,download)==b"PK-public-source"
        assert b["receipt"]["cache_hits"]==1
        assert not calls
        assert s.source_bytes("dwd",URL.replace("test","other"),None,100,download)==b"PK-public-source"
        assert len(calls)==1
    f=tmp_path/(s._key("dwd",URL,None)+".source")
    f.write_bytes(b"corrupt")
    with s.source_scope(force=True) as b:
        assert s.source_bytes("dwd",URL,None,100,download)==b"PK-public-source"
        assert b["receipt"]["cache_errors"]==1
    with pytest.raises(ValueError):
        with s.source_scope(force=True):
            s.source_bytes("dwd",URL,None,100,download)
            raise ValueError("schema rejected")
    assert not f.exists()
    with s.source_scope(force=True):
        s.source_bytes("dwd",URL,None,100,download)
    monkeypatch.setattr(s,"_TTL",0)
    with s.source_scope(force=True) as b:
        s.source_bytes("dwd",URL,None,100,download)
        assert b["receipt"]["network_requests"]==1

def test_transport_limit_and_production_default(monkeypatch,tmp_path):
    monkeypatch.delenv("IGE_R247B_SOURCE_ACQUISITION",raising=False)
    monkeypatch.setenv("IGE_R247B_SOURCE_CACHE",str(tmp_path))
    with s.source_scope() as scope:assert scope is not None
    monkeypatch.setenv("IGE_R247B_SOURCE_ACQUISITION","0")
    with s.source_scope() as scope:assert scope is None
    with s.source_scope(force=True):
        assert s.collect_chunks(iter([b"abc",b"def"]),6)==b"abcdef"
        with pytest.raises(ValueError):s.collect_chunks(iter([b"abc",b"def"]),5)

def test_incremental_assembly_matches_reference_and_retains_conflicts():
    frames=[pd.DataFrame({"value":[float(i),float(i+1)]},index=pd.date_range("2020-01-01",periods=2,freq="h",tz="UTC")+pd.Timedelta(hours=2*i)) for i in range(8)]
    with s.source_scope(force=True) as scope:
        a=s.FrameAssembly()
        for f in frames:a.add(f)
        assert len(a.frames())==1
        assert scope["receipt"]["assembly_merges"]==7
        pd.testing.assert_frame_equal(pd.concat(a.frames()),pd.concat(frames))
        a.add(frames[-1])
        assert pd.concat(a.frames()).index.has_duplicates
    for provider in ("geosphere","dwd","meteoswiss"):
        plan=s.request_plan(411456,20,provider=provider,flags=2)
        assert plan["selected_width"]==22
        assert plan["conservative_admission_bytes"]==request_bytes(411456,20,provider=provider,flags=2)
