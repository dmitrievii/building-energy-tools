"""R2.35-Q HF2 actual cache schema; diagnostic-only, no provider acquisition."""
import json
from types import SimpleNamespace
from time import monotonic
from epw_climate_analyzer import measured_comparison_ui as ui
from epw_climate_analyzer import measured_public_cache as public
from epw_climate_analyzer import measured_comparison as compare
from epw_climate_analyzer.byte_cache import pool,cache_inventory

def test_real_public_cache_inventory_qualification_payload(monkeypatch):
    # This is the explicitly supported legacy rollback schema. The persistent
    # index/details contract is independently exercised by R2.36 FINAL tests.
    monkeypatch.setenv("IGE_R236_STARTUP","0")
    c=pool("r235a_public_measured_catalogue",public.BUDGET,1,public.TTL)
    c.clear()
    try:
        snapshot,receipt=public.get_snapshot(cache=c,builder=lambda:dict(
            id="hf2-test",created=monotonic(),build_seconds=0.,errors={},fixture="metadata"))
        assert receipt["retained"] and receipt["entries"]==1
        state={}
        first=ui.qualification_memory_payload(state,"basket")
        assert first["phase"]=="basket" and first["slots"]==[] and first["protected"]
        records=[x for x in cache_inventory() if x["cache"]=="r235a_public_measured_catalogue"]
        assert first["caches"]==records and len(records)==1
        assert records[0]["estimated_bytes"]==receipt["estimated_bytes"]
        assert records[0]["builds"]==receipt["builds"]
        assert records[0]["entries"]==1
        assert json.loads(json.dumps(first))["caches"][0]["cache"]=="r235a_public_measured_catalogue"
        assert compare.KEY not in state
    finally:
        c.clear()

def test_disabled_diagnostics_do_not_touch_state(monkeypatch):
    monkeypatch.delenv("IGE_R235Q_CLOUD_BROWSER",raising=False)
    # No Streamlit runtime or session_state is provided when diagnostics are off.
    assert ui.qualification_memory(SimpleNamespace(),"basket") is None
