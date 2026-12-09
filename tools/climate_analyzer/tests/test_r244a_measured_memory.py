"""R2.44A safety admission and ownership contracts."""
from contextlib import nullcontext
from datetime import date
from threading import Thread
from types import SimpleNamespace
import pytest
from epw_climate_analyzer import measured_memory as m
from epw_climate_analyzer.byte_cache import ByteLRU

@pytest.mark.parametrize("resolution,expected",[
    ("10min",324336*6),("hourly",324336),("daily",13514),("monthly",444),("annual",37),
    ("h",324336),("m",444),("y",37),
])
def test_inclusive_request_count(resolution,expected):
    assert m.requested_rows(date(1990,1,1),date(2026,12,31),resolution)==expected

def test_resolution_and_bounds_are_not_silently_modified():
    with pytest.raises(ValueError):
        m.requested_rows(date(2026,1,2),date(2026,1,1),"hourly")
    with pytest.raises(ValueError):
        m.requested_rows(date(2026,1,1),date(2026,1,2),"unknown")
    assert m.request_bytes(324336,5,flags=5)>m.request_bytes(324336,5)
    assert m.request_bytes(324336,5,provider="meteoswiss")>m.request_bytes(324336,5)

def test_rejected_download_never_calls_fetch_or_replaces_active(monkeypatch):
    monkeypatch.setattr(m.memory,"container_memory",lambda:(900*m.MIB,1024*m.MIB))
    monkeypatch.setattr(m.memory,"_trim_allocator",lambda:None)
    old=object()
    state={"active_canonical_climate":old,"_p6_report_items":["saved"],"_r235c_measured_basket":{"a":"saved"}}
    st=SimpleNamespace(session_state=state,spinner=lambda label:nullcontext())
    def forbidden(*args):pytest.fail("Refused operation must not fetch or activate")
    with pytest.raises(m.AdmissionError,match="Previously loaded"):
        m.load(st,"Load","geosphere","hourly",date(1990,1,1),date(2026,12,31),["tl"],[],forbidden,forbidden)
    assert state["active_canonical_climate"] is old
    assert state["_p6_report_items"]==["saved"]
    assert state["_r235c_measured_basket"]=={"a":"saved"}

def test_activation_rechecks_live_headroom(monkeypatch):
    import pandas as pd
    reading=[(128*m.MIB,1024*m.MIB)]
    monkeypatch.setattr(m.memory,"container_memory",lambda:reading[0])
    old=object()
    st=SimpleNamespace(session_state={"active_canonical_climate":old},spinner=lambda label:nullcontext())
    def fetch():
        reading[0]=(990*m.MIB,1024*m.MIB)
        return SimpleNamespace(data=pd.DataFrame({"tl":[1.]}))
    with pytest.raises(m.AdmissionError,match="activation"):
        m.load(st,"Load","geosphere","hourly",date(2025,1,1),date(2025,1,2),["tl"],[],fetch,
               lambda v:pytest.fail("Activation must be refused"))
    assert st.session_state["active_canonical_climate"] is old
    reading[0]=(128*m.MIB,1024*m.MIB)
    with m.operation("next operation",m.MIB):pass

def test_shared_lease_reentrant_and_released_after_exception(monkeypatch):
    monkeypatch.setattr(m.memory,"container_memory",lambda:(128*m.MIB,1024*m.MIB))
    results=[]
    def contender():
        try:
            with m.operation("other session",m.MIB):results.append("entered")
        except m.AdmissionError:results.append("busy")
    with pytest.raises(RuntimeError,match="fixture"):
        with m.operation("first session",m.MIB):
            with m.operation("nested",m.MIB):pass
            t=Thread(target=contender);t.start();t.join(timeout=5)
            assert not t.is_alive() and results==["busy"]
            raise RuntimeError("fixture")
    t=Thread(target=contender);t.start();t.join(timeout=5)
    assert not t.is_alive() and results==["busy","entered"]

def test_checkpoint_and_cache_share_actual_cgroup_headroom(monkeypatch):
    reading=[(128*m.MIB,1024*m.MIB)]
    monkeypatch.setattr(m.memory,"container_memory",lambda:reading[0])
    cache=ByteLRU("test",8*m.MIB,4)
    with m.operation("request",m.MIB):
        assert cache.put("a",b"old")
        reading[0]=(900*m.MIB,1024*m.MIB)
        with pytest.raises(m.AdmissionError):m.checkpoint("archive",32*m.MIB)
        assert not cache.put("b",b"new")
        assert cache.get("a")==b"old"
    assert m.checkpoint("standalone") is None

def test_fallback_is_bounded_when_container_limit_unavailable(monkeypatch):
    monkeypatch.setattr(m.memory,"container_memory",lambda:None)
    assert m.require(32*m.MIB,"small")["container"] is None
    with pytest.raises(m.AdmissionError):
        m.require(m.FALLBACK_WORKING_BYTES+1,"unknown large")

def test_large_csv_is_not_serialized_until_explicit_request():
    class Frame:
        columns=["a","b"]
        def __len__(self):return 150000
    class St:
        session_state={}
        clicked=False
        result=None
        def button(self,*args,**kw):return self.clicked
        def download_button(self,*args,**kw):self.result=(args,kw)
    st=St();calls=[]
    def serialize():calls.append(True);return b"exact,source"
    m.native_download(st,Frame(),"Native","source.csv","native",serialize)
    assert not calls and st.result is None
    st.clicked=True
    m.native_download(st,Frame(),"Native","source.csv","native",serialize)
    assert calls==[True]
    assert st.result[0]==("Native",b"exact,source")
    assert st.result[1]["file_name"]=="source.csv"
    assert st.result[1]["on_click"]=="ignore"


def test_bound_analysis_preserves_reserve_and_full_preparation_gate(monkeypatch):
    import pandas as pd
    n=402672
    # A lightweight shape witness, no large fixture allocation.
    class Shape:
        columns=range(27)
        def __len__(self):return n
    ds=SimpleNamespace(data=Shape())
    state={"active_canonical_climate":ds}
    reading=[(738*m.MIB,1536*m.MIB)]
    monkeypatch.setattr(m.memory,"container_memory",lambda:reading[0])
    monkeypatch.setattr(m.memory,"_trim_allocator",lambda:None)
    assert m.analysis_bytes(n,27)>606*m.MIB
    with pytest.raises(m.AdmissionError):
        with m.analysis(ds,state):pass
    for kind in ("histogram","box","heatmap-year","native-export"):
        with m.bound_analysis(ds,state,kind=kind,rows=n) as r:
            assert r["estimated_extra_bytes"]==32*m.MIB+n*384
            assert m.checkpoint("small allocation",16*m.MIB)
    with m.bound_analysis(ds,state,kind="virtual-native-meteogram",rows=n,fields=23):
        reading[0]=(1340*m.MIB,1536*m.MIB)
        with pytest.raises(m.AdmissionError):m.checkpoint("next allocation",16*m.MIB)
    with pytest.raises(ValueError):m.bound_analysis(ds,state,kind="unknown",rows=n)
    with pytest.raises(ValueError):m.bound_analysis(ds,state,kind="histogram",rows=n,fields=27)
    assert state["active_canonical_climate"] is ds
    assert m._reserve(1536*m.MIB)==192*m.MIB
