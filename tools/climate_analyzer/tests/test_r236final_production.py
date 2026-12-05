"""R2.36 FINAL production activation and actual cache ownership."""
from epw_climate_analyzer import measured_release_profile as profile
from epw_climate_analyzer import measured_startup as startup
from epw_climate_analyzer import measured_comparison_ui as ui
from epw_climate_analyzer.byte_cache import pool,MIB
from test_r236_startup import fixture

def test_normal_profile_activates_persistent_catalogue_and_preserves_rollback():
    env={}
    assert profile.configure(env,default=True)
    assert env["IGE_R236_STARTUP"]=="1"
    old={"IGE_R235_RELEASE_PROFILE":"1","IGE_R236_STARTUP":"0"}
    assert profile.configure(old) and old["IGE_R236_STARTUP"]=="0"
    disabled={"IGE_R235_RELEASE_PROFILE":"0"}
    assert not profile.configure(disabled,default=True)
    assert "IGE_R236_STARTUP" not in disabled

def test_real_index_receipt_reuses_public_index(tmp_path,monkeypatch):
    target=tmp_path/"measured.sqlite"
    startup.write_snapshot(target,fixture(),require_complete=False)
    monkeypatch.setattr(startup,"path",lambda:target)
    monkeypatch.setattr(startup,"seed_path",lambda:tmp_path/"no-bundled-fixture.sqlite")
    monkeypatch.setattr(startup,"request_refresh",lambda:False)
    monkeypatch.setenv("IGE_R236_STARTUP","1")
    cache=pool("r236_public_catalogue_index",16*MIB,1);cache.clear()
    try:
        a,first=startup.get_browser_index()
        b,second=startup.get_browser_index()
        assert a is b and first["source"]=="persistent"
        assert not first["index_cache"]["hit"] and second["index_cache"]["hit"]
        assert first["index_cache"]["builds"]==second["index_cache"]["builds"]
        assert second["index_cache"]["entries"]==1 and second["index_cache"]["retained"]
        records=ui.qualification_memory_payload({},"basket")["caches"]
        index=next(c for c in records if c["cache"]=="r236_public_catalogue_index")
        assert index["estimated_bytes"]==second["index_cache"]["estimated_bytes"]
    finally:cache.clear()
