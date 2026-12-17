"""R2.35A selection and cache contracts; all fixtures are synthetic."""
from datetime import date
from time import monotonic
import pandas as pd
import pytest
from epw_climate_analyzer import measured_session as session, measured_public_cache as public
from epw_climate_analyzer.byte_cache import ByteLRU,MIB
from epw_climate_analyzer.measured_catalogue import MEASURED_SELECTION_KEY as SELECT

def catalog():
    return pd.DataFrame([
        dict(country="AUT",dataset="GeoSphere Austria",provider="geosphere",station_group_id="geosphere:105"),
        dict(country="AUT",dataset="GeoSphere Austria",provider="geosphere",station_group_id="geosphere:106"),
        dict(country="DEU",dataset="DWD",provider="dwd",station_group_id="dwd:00044"),
        dict(country="CHE",dataset="MeteoSwiss — SwissMetNet",provider="meteoswiss:smn",station_group_id="meteoswiss:smn:BER"),
        dict(country="CHE",dataset="MeteoSwiss — Swiss NBCN",provider="meteoswiss:nbcn",station_group_id="meteoswiss:nbcn:BER"),
    ])

def test_country_dataset_filter_restore_and_stale_search_refusal():
    state={"dataset":["GeoSphere Austria"]}
    cats=catalog()
    session.dataset_choices(state,cats,["AUT"],"dataset")
    at=session.filter_scope(state,["AUT"],["GeoSphere Austria"])
    state[session.SEARCH]={"query":"105","selected":"105","choice":{"kind":"station","group_id":"geosphere:105"}}
    state[SELECT]="geosphere:106"
    session.remember_station(state,at,"geosphere",state[SELECT])
    assert session.dataset_choices(state,cats,["DEU"],"dataset")==["DWD"]
    assert state["dataset"]==[]
    state["dataset"]=["DWD"]
    de=session.filter_scope(state,["DEU"],state["dataset"])
    assert state[session.SEARCH]["choice"] is None
    session.restore_station(state,cats[cats.country.eq("DEU")],de,SELECT)
    assert SELECT not in state
    state[SELECT]="dwd:00044"
    session.remember_station(state,de,"dwd",state[SELECT])
    assert session.dataset_choices(state,cats,["AUT"],"dataset")==["GeoSphere Austria"]
    assert state["dataset"]==["GeoSphere Austria"]
    session.restore_station(state,cats[cats.country.eq("AUT")],at,SELECT)
    assert state[SELECT]=="geosphere:106"

def test_dependent_country_dataset_options_and_roundtrip():
    cats=catalog()
    state={}
    assert len(session.dataset_choices(state,cats,[],"dataset"))==4
    state["dataset"]=["GeoSphere Austria"]
    assert session.dataset_choices(state,cats,["AUT"],"dataset")==["GeoSphere Austria"]
    assert state["dataset"]==["GeoSphere Austria"]
    assert session.dataset_choices(state,cats,["CHE"],"dataset")==["MeteoSwiss — Swiss NBCN","MeteoSwiss — SwissMetNet"]
    assert state["dataset"]==[]
    state["dataset"]=["MeteoSwiss — SwissMetNet"]
    assert session.dataset_choices(state,cats,["DEU"],"dataset")==["DWD"]
    assert state["dataset"]==[]
    assert session.dataset_choices(state,cats,["AUT"],"dataset")==["GeoSphere Austria"]
    assert state["dataset"]==["GeoSphere Austria"]
    assert len(session.dataset_choices(state,cats,[],"dataset"))==4
    assert state["dataset"]==["GeoSphere Austria"]
    assert session.dataset_choices(state,cats,["CHE"],"dataset")==["MeteoSwiss — Swiss NBCN","MeteoSwiss — SwissMetNet"]
    assert state["dataset"]==["MeteoSwiss — SwissMetNet"]


def test_same_native_id_independent_network_scope_and_bounded_drafts():
    state={}
    cats=catalog()
    for network in ("smn","nbcn"):
        scope=(("CHE",),(network,))
        sid="meteoswiss:"+network+":BER"
        session.remember_station(state,scope,"meteoswiss:"+network,sid)
    smn=(("CHE",),("smn",))
    session.restore_station(state,cats[cats.provider.eq("meteoswiss:smn")],smn,SELECT)
    assert state[SELECT]=="meteoswiss:smn:BER"
    state["active_canonical_climate"]=object()
    for n in range(session.MAX_STATIONS+1):
        sid=str(n)
        session.visit_request(state,"geosphere",sid)
        state["r235_at_"+sid+"_resolution"]="hourly"
    assert "r235_at_0_resolution" not in state
    assert "r235_at_1_resolution" in state
    assert len(state[session.REQUEST_HISTORY])==session.MAX_STATIONS
    assert "active_canonical_climate" in state

def test_public_snapshot_single_build_partial_retry_and_pressure_cleanup():
    cache=ByteLRU("fixture",2*MIB,1,public.TTL)
    calls=[]
    def build():
        calls.append(1)
        return dict(id=str(len(calls)),created=monotonic(),build_seconds=.1,
                    errors={},measured=catalog())
    first,c1=public.get_snapshot(cache,builder=build)
    second,c2=public.get_snapshot(cache,builder=build)
    assert first is second and len(calls)==1 and not c1["hit"] and c2["hit"]
    assert c2["retained"] and 0<c2["estimated_bytes"]<=c2["budget_bytes"]
    cache.clear()
    third,_=public.get_snapshot(cache,builder=build)
    assert third is not first and len(calls)==2
    third["errors"]={"DWD":"fixture"}
    third["created"]=monotonic()-public.PARTIAL_RETRY-1
    fourth,c4=public.get_snapshot(cache,builder=build)
    assert fourth is not third and not c4["hit"] and len(calls)==3

def test_oversize_public_snapshot_is_not_retained():
    cache=ByteLRU("fixture",512,1,public.TTL)
    def build():
        return dict(id="fixture",created=monotonic(),build_seconds=.1,errors={},large=b"x"*4096)
    _,receipt=public.get_snapshot(cache,builder=build)
    assert not receipt["retained"] and receipt["entries"]==0

def test_public_snapshot_parallel_provider_failure_isolation():
    from types import SimpleNamespace
    from threading import Barrier
    rendezvous=Barrier(3,timeout=5)
    frame=catalog().iloc[:1].assign(station_id="105",name="AT",latitude=48.,longitude=16.,
                                    available_resolutions=[("hourly",)])
    def at():
        rendezvous.wait()
        return frame,SimpleNamespace(_metadata={}),{}
    def de():
        rendezvous.wait()
        raise ValueError("fixture failure")
    def ch():
        rendezvous.wait()
        return {},{},{}
    result=public.build_snapshot(at,de,ch)
    assert result["measured"].station_group_id.tolist()==["geosphere:105"]
    assert "DWD" in result["errors"] and len(result["errors"])>=7
