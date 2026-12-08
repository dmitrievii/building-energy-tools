import json
import pytest
from epw_climate_analyzer import website_performance_probe as p

def test_interval_union_no_nested_double_count():
    spans=[{"start_s":0.,"end_s":3.},{"start_s":1.,"end_s":2.},{"start_s":2.,"end_s":5.},{"start_s":6.,"end_s":7.}]
    assert p.interval_union(spans)==6.
    assert p.interval_union([])==0.

def test_disabled_and_context_isolation(monkeypatch):
    monkeypatch.delenv("IGE_R246A_CENSUS",raising=False)
    assert p.begin() is None and p.clock() is None
    monkeypatch.setenv("IGE_R246A_CENSUS","1")
    monkeypatch.setattr(p,"_sample",lambda:{"used":1,"limit":100})
    monkeypatch.setattr(p,"install_transport_probe",lambda:None)
    one=p.begin()
    p.count("cache.test.hit")
    p.operation("science",("secret key",),"build")
    p.operation("science",("secret key",),"build")
    two=p.begin()
    assert not p._RUN.get()["counters"]
    p.finish(two,None,False,"Temperature")
    assert p._RUN.get()["counters"]["cache.test.hit"]==1
    class St:
        session_state={}
        def container(self,**kwargs):
            from contextlib import nullcontext
            return nullcontext()
        def text(self,value):self.value=json.loads(value)
    st=St()
    p.finish(one,st,True,"Temperature")
    assert p.clock() is None
    assert st.value["same_key_repeat_builds"]=={"science":1}
    assert "secret key" not in json.dumps(st.value)
    assert st.value["sequence"]==1

def test_publication_restores_metadata_on_error(monkeypatch):
    import plotly.graph_objects as go
    import plotly.io as pio
    monkeypatch.setenv("IGE_R246A_CENSUS","1")
    monkeypatch.setattr(p,"_sample",lambda:{})
    monkeypatch.setattr(p,"install_transport_probe",lambda:None)
    token=p.begin()
    f=go.Figure(go.Scatter(x=[1,2],y=[3,4]))
    f.update_layout(meta={"canonical":True})
    before=pio.to_json(f)
    try:
        with pytest.raises(RuntimeError):
            with p.publication(f):
                assert f.layout.meta["r246a_run_id"]==p._RUN.get()["id"]
                raise RuntimeError("enqueue")
        assert pio.to_json(f)==before
    finally:p.finish(token,None,False,"Temperature")
