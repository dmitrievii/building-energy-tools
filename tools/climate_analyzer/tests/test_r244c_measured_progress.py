"""R2.44C: actual counts, stage order, service ownership and failure semantics."""
from contextlib import nullcontext
from datetime import date
from pathlib import Path
from types import SimpleNamespace
import ast
import json
import pandas as pd
import pytest
from epw_climate_analyzer import measured_memory as memory
from epw_climate_analyzer import measured_progress as progress
from epw_climate_analyzer import measured_service as service
from epw_climate_analyzer import geosphere as geo
from epw_climate_analyzer import geosphere_monthly as monthly
from epw_climate_analyzer.i18n import set_locale

class Slot:
    def __init__(self):self.fractions=[]
    def progress(self,value,text):self.fractions.append((value,text))
    def empty(self):pass

class Status:
    def __init__(self,label):self.label=label;self.slot=Slot();self.updates=[]
    def empty(self):return self.slot
    def update(self,**kwargs):self.updates.append(kwargs)

class St:
    def __init__(self,locale="en"):
        self.session_state={};set_locale(self.session_state,locale)
        self.statuses=[]
    def status(self,label,expanded):
        s=Status(label);self.statuses.append(s);return s

@pytest.fixture(autouse=True)
def admission(monkeypatch):
    monkeypatch.setattr(memory.memory,"container_memory",lambda:(128*memory.MIB,1536*memory.MIB))
    monkeypatch.setenv("IGE_R244C_BROWSER","1")

def source():
    return SimpleNamespace(data=pd.DataFrame({"value":[1.,2.]}))

@pytest.mark.parametrize("locale",["en","de","es","ru"])
@pytest.mark.parametrize("provider",["geosphere","dwd","meteoswiss"])
def test_real_source_counts_and_activation(locale,provider):
    st=St(locale);old=object();st.session_state["active_canonical_climate"]=old
    ds=source();explicit=[]
    def fetch():
        if provider=="geosphere":
            # Use actual provider event emitters, including explicit callback.
            geo._emit_progress(explicit.append,event="batch_start",completed_batches=0,
                total_batches=2,batch_number=1,query={})
            geo._emit_progress(explicit.append,event="retry",completed_batches=0,
                total_batches=2,batch_number=1,query={},attempt=2)
            geo._emit_progress(explicit.append,event="split",completed_batches=0,
                total_batches=2,batch_number=1,query={},split_depth=1)
            for i in (1,2):
                geo._emit_progress(explicit.append,event="batch_complete",completed_batches=i,
                    total_batches=2,batch_number=i,query={})
            geo._emit_progress(explicit.append,event="load_complete",completed_batches=2,
                total_batches=2,batch_number=2,query={})
        else:
            advance=progress.archive_counter(2);advance();advance()
        assert st.session_state["active_canonical_climate"] is old
        return ds
    def activate(value):
        assert st.statuses[-1].updates[-1]["label"].endswith(progress.TEXT[locale][5])
        st.session_state["active_canonical_climate"]=value
    assert memory.load(st,"Load",provider,"hourly",date(2024,1,1),date(2024,1,2),["t"],[],fetch,activate) is ds
    s=st.statuses[-1]
    assert [fraction for fraction,_ in s.slot.fractions]==[0,.5,1.]
    assert s.updates[-1]["state"]=="complete"
    assert s.updates[-1]["expanded"] is False
    assert all(update["expanded"] is True for update in s.updates[:-1])
    assert s.updates[-1]["label"].endswith(progress.TEXT[locale][6])
    r=st.session_state[progress.RECEIPT]
    assert "_r248_activation_receipt" not in st.session_state
    assert r["phase"]=="success" and r["completed"]==r["total"]==2
    assert r["unit"]==("batches" if provider=="geosphere" else "archives")
    if provider=="geosphere":
        assert r["retries"]==r["splits"]==1 and len(explicit)==6

def test_activation_receipt_only_after_bound_source_activation():
    st=St()
    ds=source()
    ds.climate_id="fixture-bound"
    ds.provenance=SimpleNamespace(source_reference="https://example.invalid/fixture")
    ds.data.attrs["r235_provider_binding"]={"station_id":"105","collection":"klima-v2-1m"}
    def fetch():
        geo._emit_progress(None,event="batch_start",completed_batches=0,total_batches=1,batch_number=1,query={})
        geo._emit_progress(None,event="batch_complete",completed_batches=1,total_batches=1,batch_number=1,query={})
        return ds
    def activate(value):
        assert "_r248_activation_receipt" not in st.session_state
        st.session_state["active_canonical_climate"]=value
    memory.load(st,"Load","geosphere","monthly",date(2024,1,1),date(2024,1,31),["t"],[],fetch,activate)
    receipt=st.session_state["_r248_activation_receipt"]
    assert receipt["binding"]["station_id"]=="105" and receipt["rows"]==2
    assert receipt["source_reference"]==ds.provenance.source_reference
    assert st.session_state["active_canonical_climate"] is ds
    def fail():
        raise ValueError("provider failure")
    with pytest.raises(ValueError,match="provider failure"):
        memory.load(st,"Load","geosphere","monthly",date(2024,1,1),date(2024,1,31),["t"],[],fail,activate)
    assert "_r248_activation_receipt" not in st.session_state
    assert st.session_state["active_canonical_climate"] is ds
    assert st.session_state[progress.RECEIPT]["phase"]=="error"


def test_monthly_callback_and_failure_no_false_success():
    st=St()
    with pytest.raises(ValueError,match="fixture failure"):
        with progress.display(st,"Load","geosphere"):
            monthly._emit_progress(None,event="batch_start",completed=0,total=2,batch_number=1,query={})
            monthly._emit_progress(None,event="batch_complete",completed=1,total=2,batch_number=1,query={})
            raise ValueError("fixture failure")
    r=st.session_state[progress.RECEIPT]
    assert r["phase"]=="error" and r["completed"]==1 and r["total"]==2
    assert st.statuses[-1].updates[-1]["state"]=="error"
    assert st.statuses[-1].updates[-1]["expanded"] is True
    progress.emit("batch_complete",2,2,"batches")
    assert st.session_state[progress.RECEIPT]==r

def test_admission_refusal_does_not_fake_progress_or_replace_source(monkeypatch):
    st=St();old=object();st.session_state["active_canonical_climate"]=old
    monkeypatch.setattr(memory.memory,"container_memory",lambda:(1500*memory.MIB,1536*memory.MIB))
    def forbidden(*args):pytest.fail("Memory refusal must precede provider request")
    with pytest.raises(memory.AdmissionError):
        memory.load(st,"Load","dwd","hourly",date(1990,1,1),date(2026,12,31),["t"],[],forbidden,forbidden)
    assert st.session_state["active_canonical_climate"] is old
    assert st.statuses[-1].slot.fractions==[]
    assert st.session_state[progress.RECEIPT]["phase"]=="error"

def test_no_qualification_receipts_in_production(monkeypatch):
    for k in ("IGE_R244C_BROWSER","IGE_R235HF1_BROWSER","IGE_R235A_BROWSER","IGE_R233C3_BROWSER","IGE_R236_BROWSER","IGE_R235Q_CLOUD_BROWSER"):
        monkeypatch.delenv(k,raising=False)
    assert not progress.qualification() and not service.qualification_receipts()
    st=St()
    with progress.display(st,"Load","dwd"):
        advance=progress.archive_counter(1);advance()
    assert progress.RECEIPT not in st.session_state

def test_catalogue_receipt_contains_only_metadata_and_selection_resets():
    st=St()
    frames={"geosphere":pd.DataFrame({"station_id":["105"]}),"dwd":pd.DataFrame({"station_id":["0044","0050"]})}
    service.remember(st.session_state,frames,{"age_seconds":5,"refresh_running":True,"snapshot_id":"fixture"},{"DWD archive":"offline"})
    record=st.session_state[service.KEY]
    assert record["counts"]=={"geosphere":1,"dwd":2}
    assert record["age_seconds"]==5 and record["errors"]=={"DWD archive":"offline"}
    json.dumps(record)
    service.select_station(st.session_state,"geosphere","105")
    st.session_state["_r244c_open_station_audit"]=True
    service.select_station(st.session_state,"geosphere","105")
    assert st.session_state["_r244c_open_station_audit"]
    service.select_station(st.session_state,"dwd","0044")
    assert "_r244c_open_station_audit" not in st.session_state

def test_service_route_lazy_and_station_identity(monkeypatch):
    from epw_climate_analyzer import measured_integration as integration
    from epw_climate_analyzer import station_year_ui
    from epw_climate_analyzer import geosphere
    from streamlit.testing.v1 import AppTest
    calls=[]
    station=SimpleNamespace(station_id="105")
    monkeypatch.setattr(integration,"at_metadata",lambda key: calls.append(key) or {"fixture":True})
    monkeypatch.setattr(geosphere,"parse_stations",lambda metadata:[station])
    monkeypatch.setattr(station_year_ui,"render_station_year",lambda st,s,meta:st.write("Exact audit station "+s.station_id))
    script="""
import streamlit as st
from epw_climate_analyzer import measured_service as service
from epw_climate_analyzer.i18n import set_locale
set_locale(st.session_state,'en')
service.select_station(st.session_state,'geosphere','105')
service.render(st)
"""
    app=AppTest.from_string(script).run()
    assert not app.exception and not calls
    assert len(app.checkbox)==1
    app.checkbox[0].check().run()
    assert not app.exception and len(calls)==1
    assert any("Exact audit station 105" in x.value for x in app.markdown)

def test_production_source_dispatch_and_service_placement():
    root=Path(__file__).resolve().parents[1]
    source=(root/"app.py").read_text()
    at=(root/"epw_climate_analyzer/measured_integration.py").read_text()
    startup=(root/"epw_climate_analyzer/measured_startup.py").read_text()
    sidebar=(root/"epw_climate_analyzer/sidebar_layout.py").read_text()
    assert "render_station_year(" not in source and "render_station_year(" not in at
    assert "service.remember(st.session_state,catalogues,cache_receipt,errors)" in source
    assert "if service.qualification_receipts():" in source
    assert "st.caption(f\"{l[1]}:" not in startup
    assert "render_measured_service(st)" in sidebar
    for name in ("dwd.py","dwd_provider.py","meteoswiss_networks.py"):
        text=(root/"epw_climate_analyzer"/name).read_text()
        assert "archive_counter(" in text and "advance()" in text
        ast.parse(text)
