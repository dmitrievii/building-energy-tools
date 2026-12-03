"""R2.34C native calendar qualification. Fixtures are not live observations."""
import os
from datetime import datetime, timezone, timedelta
from unittest.mock import patch

import pandas as pd
import pytest

from epw_climate_analyzer import geosphere as geo
from epw_climate_analyzer.geosphere_calendar import (
    GeoSphereCalendarAdapter, ALL_COLLECTIONS, DAILY, ANNUAL, RAW_LABEL_COLUMN, calendar_batches,
)
from epw_climate_analyzer.provider_contract import ProviderRegistry, StationKey, ObservationRequest
from epw_climate_analyzer.native_calendar_ui import coverage_table, PAGES

UTC=timezone.utc

def meta():
    return {"stations":[{"id":"105","name":"Fixture station","lat":48.2,"lon":16.3}],
            "parameters":[{"name":"tl_mittel","unit":"°C","description":"Provider statistic"},
                          {"name":"rr","unit":"mm"},{"name":"tl_mittel_flag","unit":"code"}]}

def response(station,labels,values):
    return {"timestamps":labels,"features":[{"properties":{
        "station":{"id":station},"parameters":{v:{"data":x} for v,x in values.items()}}}]}

@pytest.fixture
def adapter():
    saved=dict(geo.GEOSPHERE_RESOURCES)
    try:
        yield GeoSphereCalendarAdapter(calendar_metadata_loader=lambda **kwargs:meta())
    finally:
        geo.GEOSPHERE_RESOURCES.clear()
        geo.GEOSPHERE_RESOURCES.update(saved)

def request(spec,start,end,variables=("tl_mittel","rr"),flags=("tl_mittel_flag",)):
    return ObservationRequest(station=StationKey(spec.key,"105"),variable_ids=variables,
        start_utc=datetime.fromisoformat(start).replace(tzinfo=UTC),
        end_utc=datetime.fromisoformat(end).replace(tzinfo=UTC),quality_flag_ids=flags)

def test_all_five_resources_are_registered_not_admitted(adapter):
    registry=ProviderRegistry()
    registry.register(adapter)
    assert set(registry.collections(admitted_only=False))==set(ALL_COLLECTIONS)
    assert len(ALL_COLLECTIONS)==5
    assert registry.collections()==()
    assert len(adapter.stations(DAILY.key))==1
    assert adapter.stations(DAILY.key)[0].key != adapter.stations(ANNUAL.key)[0].key
    with pytest.raises(PermissionError):
        registry.fetch_bound(request(DAILY,"2024-01-01","2024-01-02"))

@pytest.mark.parametrize("spec,start,stop,expected",[
    (DAILY,"2023-02-01","2023-03-01",28),
    (DAILY,"2024-02-01","2024-03-01",29),
    (DAILY,"2024-01-01","2025-01-01",366),
    (ANNUAL,"1768-01-01","2025-01-01",257),
])
def test_calendar_counts(adapter,spec,start,stop,expected):
    req=request(spec,start,stop)
    assert adapter.estimate_records(req)==expected
    assert adapter.estimate_datapoints(req)==3*expected

@pytest.mark.parametrize("spec,start,stop",[
    (DAILY,"2024-02-27","2024-03-05"),
    (ANNUAL,"2019-01-01","2026-01-01"),
])
def test_bounded_nonoverlapping_batches(spec,start,stop):
    req=request(spec,start,stop)
    batches=list(calendar_batches(req,("tl_mittel","rr"),max_datapoints=4))
    assert len(batches)==4
    for (_,end,_),(next_start,_,_) in zip(batches,batches[1:]):
        assert end==next_start
    assert batches[0][0]==pd.Timestamp(req.start_utc)
    assert batches[-1][1]==pd.Timestamp(req.end_utc)
    assert batches[0][2]["station_ids"]=="105"

@pytest.mark.parametrize("spec,start,stop,labels,expected",[
    (DAILY,"2024-02-27","2024-03-02",["2024-02-27T00:00+00:00","2024-02-29T00:00+00:00","2024-03-01T00:00+00:00"],4),
    (ANNUAL,"2020-01-01","2024-01-01",["2020-01-01T00:00+00:00","2022-01-01T00:00+00:00","2023-01-01T00:00+00:00"],4),
])
def test_native_values_and_gaps_retained(adapter,spec,start,stop,labels,expected):
    req=request(spec,start,stop)
    raw=response("105",labels,{"tl_mittel":[4.5,None,9.5],"rr":[0.,None,42.],
                              "tl_mittel_flag":[10,None,20]})
    registry=ProviderRegistry()
    registry.register(adapter)
    registry.admit(spec.key)
    with patch.object(geo,"_bounded_get_json",return_value=raw) as transfer:
        bound=registry.fetch_bound(req)
    assert transfer.call_args.args[0]==spec.endpoint
    assert bound.dataset.data[RAW_LABEL_COLUMN].tolist()==labels
    assert bound.dataset.data["rr"].dropna().tolist()==[0.,42.]
    assert bound.dataset.data["tl_mittel"].dropna().tolist()==[4.5,9.5]
    assert bound.dataset.data[geo.quality_flag_column("tl_mittel")].dropna().tolist()==[10,20]
    assert len(bound.dataset.data)==3 # missing periods not fabricated
    assert bound.dataset.data.attrs["native_calendar_capability_only"] is True
    assert bound.measurement_bounds_known is False
    assert "original provider reference labels retained" in bound.reference_label_origin
    table=coverage_table(bound.dataset)
    assert table["Expected"].tolist()==[expected,expected]
    assert table["Numeric"].tolist()==[2,2]
    assert table["Coverage"].tolist()==[50.,50.]
    assert "Temperature" not in PAGES and "Shading analysis" not in PAGES
    a,b=bound.calendar_label_bounds(bound.dataset.data.index[0])
    assert b-a==(timedelta(days=366) if spec==ANNUAL else timedelta(days=1))

@pytest.mark.parametrize("wrong_labels,station",[
    (["2024-02-27T00:00+00:00"],"wrong"),
    (["2024-02-26T00:00+00:00"],"105"),
    (["2024-02-27T00:00+00:00","2024-02-27T12:00+00:00"],"105"),
])
def test_wrong_station_or_period_rejected(adapter,wrong_labels,station):
    req=request(DAILY,"2024-02-27","2024-03-02",("tl_mittel",),())
    with patch.object(geo,"_bounded_get_json",return_value=response(station,wrong_labels,
                        {"tl_mittel":[4.]*len(wrong_labels)})):
        with pytest.raises(ValueError):
            adapter.fetch_bound(req)

def test_partial_year_and_unmatched_flag_rejected(adapter):
    with pytest.raises(ValueError):
        adapter.estimate_records(request(ANNUAL,"2024-02-01","2025-01-01"))
    with pytest.raises(ValueError):
        adapter.estimate_records(request(DAILY,"2024-01-01","2024-01-02",("rr",),("tl_mittel_flag",)))

@pytest.mark.skipif(os.environ.get("IGE_R234C_LIVE")!="1",reason="Explicit live qualification only")
@pytest.mark.parametrize("spec",[DAILY,ANNUAL])
def test_live_native_archive(spec):
    adapter=GeoSphereCalendarAdapter()
    station_key=StationKey(spec.key,"105")
    stations=adapter.stations(spec.key)
    assert any(s.key==station_key for s in stations),"Wien Hohe Warte native ID not present"
    variables={v.native_id:v for v in adapter.variables(station_key)}
    assert "rr" in variables,"Live precipitation parameter identity not confirmed"
    req=request(spec,"2024-01-01","2025-01-01",("rr",),())
    bound=adapter.fetch_bound(req)
    assert bound.dataset.data["rr"].notna().any()
    assert len(bound.dataset.data)<=adapter.estimate_records(req)
    print("R234C LIVE",spec.key.collection,bound.dataset.provenance.source_reference,
          len(bound.dataset.data),coverage_table(bound.dataset).to_dict("records"))


@pytest.mark.parametrize("spec",[DAILY,ANNUAL])
def test_shared_selector_candidate_and_analysis_route(adapter,spec,monkeypatch):
    from types import SimpleNamespace
    from epw_climate_analyzer import source_parity_ui as parity, native_calendar_ui as ui
    calls=[]
    def selectbox(label,options,**kwargs):
        assert spec.key.collection in options
        assert len(options)==5
        assert kwargs["key"].startswith("geosphere_resource_id__i18n_")
        assert options[kwargs["index"]]==spec.key.collection
        return spec.key.collection
    from contextlib import nullcontext
    fake=SimpleNamespace(session_state={"geosphere_resource_id":spec.key.collection},
                         selectbox=selectbox,caption=lambda *a,**k:None,
                         container=lambda **kwargs:nullcontext())
    legacy=SimpleNamespace(st=fake,_ensure_geosphere_dependencies=lambda:None)
    monkeypatch.setattr(parity,"st",fake)
    monkeypatch.setattr(parity,"provider_text",lambda state,value:value)
    monkeypatch.setattr(ui,"resource_label",lambda state,resource:resource)
    monkeypatch.setenv(ui.ENV,"1")
    monkeypatch.setattr(ui,"metadata_bundle",lambda resource:("metadata",resource))
    parity._render_geosphere_resource_selector(legacy,lambda:calls.append(legacy.cached_geosphere_metadata_bundle()))
    assert calls==[("metadata",spec.key.collection)]
    monkeypatch.setattr(ui,"render_analysis",lambda legacy,dataset:calls.append("native-analysis"))
    data=pd.DataFrame()
    data.attrs["native_calendar_capability_only"]=True
    parity._render_canonical_analysis(legacy,SimpleNamespace(data=data))
    assert calls[-1]=="native-analysis"


def test_nonnumeric_native_tokens_fail_closed(adapter):
    req=request(DAILY,"2024-02-27","2024-02-28",("tl_mittel",),())
    with patch.object(geo,"_bounded_get_json",return_value=response("105",
                        ["2024-02-27T00:00+00:00"],{"tl_mittel":["unqualified"]})):
        with pytest.raises(ValueError,match="nonnumeric source tokens"):
            adapter.fetch_bound(req)


def test_native_census_does_not_infer_annual_semantics():
    from epw_climate_analyzer.calendar_semantics import census
    raw=meta()
    raw["parameters"].extend([
        {"name":"cglo_j","unit":"J/cm²"},{"name":"zeitx","unit":"hhmm"},
        {"name":"gew","unit":"bool"},{"name":"tlmax","unit":"unknown"}])
    params=geo.parse_parameters(raw)
    daily={r["native_id"]:r for r in census(DAILY.key.collection,params)}
    annual={r["native_id"]:r for r in census(ANNUAL.key.collection,params)}
    assert daily["rr"]["candidate_operator"]=="sum"
    assert daily["cglo_j"]["candidate_operator"]=="sum"
    assert daily["zeitx"]["candidate_operator"] is None
    assert daily["gew"]["candidate_operator"]=="count_true"
    assert daily["tlmax"]["candidate_operator"] is None
    assert daily["tl_mittel_flag"]["kind"]=="quality_flag"
    assert daily["tl_mittel"]["quality_flag"]=="tl_mittel_flag"
    assert all(r["candidate_operator"] is None for r in annual.values())
    assert not any(r["scientific_admission"] for r in (*daily.values(),*annual.values()))
