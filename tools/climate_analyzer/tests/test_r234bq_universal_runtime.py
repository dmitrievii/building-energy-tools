"""R2.34B-Q: strict raw-response identity and runtime numerical parity.

Fixture tests use actual transport planners, parsers and numerical builders;
only the network acquisition is substituted. Live tests acquire official
provider responses once, then replay the same payload through the legacy path.
"""
from datetime import datetime, timezone
from unittest.mock import patch
import json
import hashlib
import os

import pandas as pd
import pytest

from epw_climate_analyzer import geosphere as geo, geosphere_monthly as monthly
from epw_climate_analyzer.geosphere_provider import GeoSphereAdapter, COLLECTIONS
from epw_climate_analyzer.geosphere_universal_runtime import (
    load_candidate, candidate_enabled, CANDIDATE_ENV, RECEIPT_ATTR,
)
from epw_climate_analyzer.geosphere_query_parameters import strict_provider_parameters_with_quality_flags
from epw_climate_analyzer.source_parity_longterm_hotfix import trim_empty_measured_edges


@pytest.fixture
def resource_registry():
    original = dict(geo.GEOSPHERE_RESOURCES)
    GeoSphereAdapter()
    try:
        yield
    finally:
        geo.GEOSPHERE_RESOURCES.clear()
        geo.GEOSPHERE_RESOURCES.update(original)


def payload(station_id, timestamps, values):
    properties = {"parameters": {name: {"data": series} for name, series in values.items()}}
    if station_id is not None:
        properties["station"] = {"id": station_id}
    return {"timestamps": timestamps, "features": [{"properties": properties}]}


def metadata(resource):
    names = ({"tl_mittel":"°C","rr":"mm","tl_mittel_flag":"code"}
             if resource == monthly.MONTHLY_RESOURCE_ID else
             {"tl":"°C","cglo":"W/m²","p":"hPa","tl_flag":"code"})
    return {"stations":[{"id":"00044","name":"Fixture station","lat":47.1,"lon":15.4,
                         "valid_from":"1990-01-01","valid_to":"2024-12-31","has_global_radiation":True}],
            "parameters":[{"name":n,"long_name":n,"unit":u} for n,u in names.items()]}


def binding_inputs(resource, meta, variables):
    is_monthly = resource == monthly.MONTHLY_RESOURCE_ID
    mapping = (monthly.monthly_parameter_mapping(meta) if is_monthly else
               geo.supported_parameter_mapping(meta, resource_id=resource))
    if is_monthly:
        physical = variables
        flags = tuple(v+"_flag" for v in physical if v+"_flag" in geo.parse_parameters(meta))
        select = lambda names: monthly.selected_monthly_query_parameters(meta,names,selected_flag_names=flags)
    else:
        physical = tuple(geo.resource_spec(resource).field_by_canonical[v].provider_name for v in variables)
        select = lambda names: strict_provider_parameters_with_quality_flags(meta,names,resource_id=resource)
        flags = tuple(v for v in select(physical) if v not in physical)
    return mapping,select,flags


def compare_legacy(resource, station, meta, start, end, variables, flags):
    if resource == monthly.MONTHLY_RESOURCE_ID:
        return monthly.fetch_monthly_dataset(station=station,start=start,end=end,metadata=meta,
                                             provider_parameters=variables,selected_flag_names=flags)
    with patch.object(geo,"provider_parameters_with_quality_flags",
                      side_effect=strict_provider_parameters_with_quality_flags):
        return trim_empty_measured_edges(geo.fetch_station_dataset(
            station=station,start=start,end=end,metadata=meta,resource_id=resource,
            canonical_variables=variables))


def assert_parity(candidate, legacy):
    receipt = candidate.data.attrs[RECEIPT_ATTR]
    assert receipt["schema_version"] == 1
    assert receipt["measurement_bounds_known"] is False
    pd.testing.assert_frame_equal(candidate.data,legacy.data,check_exact=True)
    attrs = {k:v for k,v in candidate.data.attrs.items() if k != RECEIPT_ATTR}
    assert attrs == legacy.data.attrs
    assert candidate.location == legacy.location
    assert candidate.temporal == legacy.temporal
    assert candidate.climate_id == legacy.climate_id
    assert candidate.provenance.source_reference == legacy.provenance.source_reference


@pytest.mark.parametrize("kind",["wrong","missing","duplicate","extra"])
def test_strict_raw_station_identity(kind):
    data = payload("00044",["2024-01-01T00:00:00Z"],{"tl":[7.]})
    if kind == "wrong":
        data["features"][0]["properties"]["station"]["id"] = "44"
    elif kind == "missing":
        del data["features"][0]["properties"]["station"]
    elif kind == "duplicate":
        data["features"].append(data["features"][0])
    else:
        data["features"].append(payload("00045",[],{})["features"][0])
    with pytest.raises(ValueError,match="strict response identity"):
        geo.parse_station_data_response(data,"00044",("tl",),strict_identity=True)


def test_legacy_default_not_changed_and_gate_off(monkeypatch):
    monkeypatch.delenv(CANDIDATE_ENV,raising=False)
    assert not candidate_enabled()
    data = payload(None,["2024-01-01T00:00:00Z"],{"tl":[7.]})
    assert geo.parse_station_data_response(data,"00044",("tl",)).iloc[0,0] == 7.
    monkeypatch.setenv(CANDIDATE_ENV,"1")
    assert candidate_enabled()


@pytest.mark.parametrize("resource", [k.collection for k in COLLECTIONS])
def test_real_transport_parser_and_runtime_parity(resource_registry,resource):
    meta=metadata(resource)
    station=geo.parse_stations(meta)[0]
    is_monthly=resource==monthly.MONTHLY_RESOURCE_ID
    start=pd.Timestamp("2024-01-15T00:00:00Z" if is_monthly else "2024-01-01T00:00:00Z")
    # Match the mature 10-min/hourly UI's inclusive end label, not a
    # manufactured 23:59 boundary. Monthly has arbitrary date selection.
    end=pd.Timestamp("2024-03-17T23:59:00Z" if is_monthly else "2024-01-01T23:50:00Z")
    if is_monthly:
        variables=("tl_mittel","rr")
        data=payload("00044",["2024-01-01T00:00:00Z","2024-02-01T00:00:00Z","2024-03-01T00:00:00Z"],
                     {"tl_mittel":[4.,None,8.],"rr":[10.,None,20.],"tl_mittel_flag":[10,None,10]})
    else:
        variables=("dry_bulb_temperature_c","global_horizontal_radiation_wh_m2","atmospheric_station_pressure_pa")
        step="10min" if resource=="klima-v2-10min" else "h"
        stamps=[t.isoformat() for t in pd.date_range(start,periods=3,freq=step)]
        data=payload("00044",stamps,{"tl":[None,7.,8.],"cglo":[None,360.,600.],
                                     "p":[None,990.,995.],"tl_flag":[None,10,10]})
    mapping,select,flags=binding_inputs(resource,meta,variables)
    def run_candidate():
        return load_candidate(resource_id=resource,station=station,start=start,end=end,
                              metadata=meta,canonical_variables=variables,supported_mapping=mapping,
                              query_selector=select)
    with patch.object(geo,"_bounded_get_json",return_value=data) as transport:
        candidate=run_candidate()
        candidate_queries=[call.kwargs["params"] for call in transport.call_args_list]
    with patch.object(geo,"_bounded_get_json",return_value=data) as transport:
        legacy=compare_legacy(resource,station,meta,start,end,variables,flags)
        legacy_queries=[call.kwargs["params"] for call in transport.call_args_list]
    assert candidate_queries == legacy_queries
    assert_parity(candidate,legacy)
    receipt=candidate.data.attrs[RECEIPT_ATTR]
    assert receipt["legacy_requested_start"] == start.isoformat()
    assert receipt["legacy_requested_end_inclusive"] == end.isoformat()
    if is_monthly:
        assert receipt["request_start_utc"].startswith("2024-01-01")
        assert receipt["request_end_exclusive_utc"].startswith("2024-04-01")
    else:
        assert candidate.data["global_horizontal_radiation_wh_m2"].iloc[0] == (
            60. if resource=="klima-v2-10min" else 360.)
    wrong=payload("00045",data["timestamps"],{})
    with patch.object(geo,"_bounded_get_json",return_value=wrong) as transport:
        with pytest.raises(ValueError,match="strict response identity"):
            run_candidate()
        assert transport.call_count == 1


# Empty measurement coverage is the only allowed reason to advance to a
# second station; transport, identity, schema, and numerical failures remain fatal.
_EMPTY_LIVE_MESSAGES = frozenset({
    "GeoSphere returned no numeric observations for the selected measured variables in the requested interval.",
    "GeoSphere returned no numeric monthly observations for the selected physical parameters.",
    "GeoSphere returned no timestamps for the selected interval.",
})

def _empty_live_failure(exc):
    return isinstance(exc, ValueError) and str(exc) in _EMPTY_LIVE_MESSAGES

def _live_candidates(stations,start,end,limit=16):
    candidates=[]
    for station in stations:
        if str(station.station_id)!="105" and not any(
                n in station.name.casefold() for n in ("graz","wien","vienna")):
            continue
        first=pd.to_datetime(station.valid_from,utc=True,errors="coerce")
        last=pd.to_datetime(station.valid_to,utc=True,errors="coerce")
        if pd.notna(first) and first>start:
            continue
        if pd.notna(last) and last.normalize()<end.normalize():
            continue
        candidates.append(station)
    return sorted(candidates,key=lambda s:(str(s.station_id)!="105",
        s.is_active is not True,s.name,s.station_id))[:limit]

def test_live_selection_only_advances_for_explicit_empty_observations():
    for message in _EMPTY_LIVE_MESSAGES:
        assert _empty_live_failure(ValueError(message))
    for exc in (ValueError("strict response identity mismatch"),
                ValueError("Malformed response"),RuntimeError("network timeout"),
                ValueError("No numeric monthly observations")):
        assert not _empty_live_failure(exc)

def test_live_candidate_order_and_metadata_bounds():
    from types import SimpleNamespace
    def station(sid,name,first,last,active=True):
        return SimpleNamespace(station_id=sid,name=name,valid_from=first,
                               valid_to=last,is_active=active)
    stations=[station("9","Graz","2020-01-01","2024-12-31"),
              station("105","Wien Hohe Warte","1900-01-01","2025-01-01"),
              station("8","Wien","2024-06-02","2025-01-01"),
              station("7","Graz","2020-01-01","2024-05-31")]
    assert [s.station_id for s in _live_candidates(stations,
        pd.Timestamp("2024-06-01T00:00Z"),pd.Timestamp("2024-06-01T23:59Z"))]==["105","9"]

@pytest.mark.skipif(os.environ.get("IGE_R234B_LIVE") != "1",reason="Explicit live qualification only")
@pytest.mark.parametrize("resource",[k.collection for k in COLLECTIONS])
def test_live_same_payload_numerical_parity(resource_registry,resource):
    meta=geo.fetch_metadata(resource_id=resource)
    is_monthly=resource==monthly.MONTHLY_RESOURCE_ID
    start=pd.Timestamp("2024-06-01T00:00:00Z")
    end=pd.Timestamp("2024-06-30T23:59:00Z" if is_monthly else "2024-06-01T23:59:00Z")
    candidates=_live_candidates(geo.parse_stations(meta),start,end)
    assert candidates,"No eligible Vienna/Graz station in live metadata"
    variables=("tl_mittel",) if is_monthly else ("dry_bulb_temperature_c",)
    mapping,select,flags=binding_inputs(resource,meta,variables)
    attempts=[]
    real_get=geo._bounded_get_json
    for station in candidates:
        captured=[]
        queries=[]
        def record(url,**kwargs):
            data=real_get(url,**kwargs)
            captured.append(data)
            queries.append(kwargs.get("params"))
            return data
        empty=None
        with patch.object(geo,"_bounded_get_json",side_effect=record):
            try:
                candidate=load_candidate(resource_id=resource,station=station,start=start,end=end,
                                         metadata=meta,canonical_variables=variables,
                                         supported_mapping=mapping,query_selector=select)
            except ValueError as exc:
                if not _empty_live_failure(exc):
                    raise
                empty=str(exc)
        assert captured,"Live probe did not receive any official payload"
        receipt={"resource":resource,"station":station.station_id,"queries":queries,
                 "decoded_payload_sha256":[hashlib.sha256(json.dumps(p,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
                                           for p in captured]}
        with patch.object(geo,"_bounded_get_json",side_effect=list(captured)) as replay:
            if empty is not None:
                # A candidate-only failure must never be treated as no coverage.
                with pytest.raises(ValueError) as rejected:
                    compare_legacy(resource,station,meta,start,end,variables,flags)
                assert str(rejected.value)==empty
                assert [c.kwargs["params"] for c in replay.call_args_list] == queries
                attempts.append({**receipt,"status":"EMPTY_BOTH","reason":empty})
                print("R234B LIVE PROBE",json.dumps(attempts[-1],ensure_ascii=False))
                continue
            legacy=compare_legacy(resource,station,meta,start,end,variables,flags)
            assert [c.kwargs["params"] for c in replay.call_args_list] == queries
        assert_parity(candidate,legacy)
        column=candidate.data.attrs[RECEIPT_ATTR]["fields"][0]["output_column"]
        assert pd.to_numeric(candidate.data[column],errors="coerce").notna().any()
        print("R234B LIVE RECEIPT",json.dumps({**receipt,"records":len(candidate.data),
              "source":candidate.provenance.source_reference,"parity":"PASS",
              "previous_empty_attempts":len(attempts)},ensure_ascii=False))
        return
    pytest.fail("No finite observations in bounded live sample: "+json.dumps(attempts,ensure_ascii=False))


@pytest.mark.parametrize("resource",[k.collection for k in COLLECTIONS])
def test_existing_selector_fetch_boundary_switch(resource_registry,resource,monkeypatch):
    from types import SimpleNamespace
    from epw_climate_analyzer import source_parity_ui as parity
    from epw_climate_analyzer import geosphere_universal_runtime as runtime
    from epw_climate_analyzer.quality_policy import PROVIDER_TO_CANONICAL_ATTR

    fake=SimpleNamespace(session_state={},selectbox=lambda *a,**k:resource,
                         caption=lambda *a,**k:None)
    legacy=SimpleNamespace(st=fake,_ensure_geosphere_dependencies=lambda:None)
    meta=metadata(resource)
    mapping,select,flags=binding_inputs(
        resource,meta,("tl_mittel",) if resource==monthly.MONTHLY_RESOURCE_ID else
        ("dry_bulb_temperature_c",))
    variables=("tl_mittel",) if resource==monthly.MONTHLY_RESOURCE_ID else ("dry_bulb_temperature_c",)
    station=geo.parse_stations(meta)[0]
    kwargs=dict(station=station,start=pd.Timestamp("2024-01-01T00:00:00Z"),
                end=pd.Timestamp("2024-01-31T23:59:00Z"),metadata=meta,
                canonical_variables=variables)
    monkeypatch.setattr(parity,"st",fake)
    monkeypatch.setattr(parity,"provider_text",lambda state,value:value)
    monkeypatch.setattr(parity,"extended_message",lambda *a,**k:"resource")
    monkeypatch.setattr(parity,"supported_parameter_mapping",lambda *a,**k:mapping)
    monkeypatch.setattr(parity,"provider_parameters_with_quality_flags",lambda meta,names,**k:select(names))
    old=SimpleNamespace(data=pd.DataFrame({"value":[1.]}))
    new=SimpleNamespace(data=pd.DataFrame({"value":[2.]}))
    captured=[]
    def original():
        captured.append(legacy.fetch_geosphere_station_dataset(**kwargs))
    with patch.object(parity,"fetch_station_dataset",return_value=old) as old_fetch, \
         patch.object(runtime,"load_candidate",return_value=new) as candidate_fetch:
        monkeypatch.delenv(CANDIDATE_ENV,raising=False)
        parity._render_geosphere_resource_selector(legacy,original)
        assert captured[-1] is old
        assert old_fetch.call_count == 1
        candidate_fetch.assert_not_called()
        monkeypatch.setenv(CANDIDATE_ENV,"1")
        parity._render_geosphere_resource_selector(legacy,original)
        assert captured[-1] is new
        assert new.data.attrs[PROVIDER_TO_CANONICAL_ATTR] == {n:f.canonical_name for n,f in mapping.items()}
        assert candidate_fetch.call_args.kwargs["resource_id"] == resource
        assert old_fetch.call_count == 1
        candidate_fetch.side_effect=ValueError("strict response identity mismatch")
        with pytest.raises(ValueError,match="strict response identity"):
            parity._render_geosphere_resource_selector(legacy,original)
        assert old_fetch.call_count == 1
        assert captured[-1] is new


@pytest.mark.parametrize("resource", [k.collection for k in COLLECTIONS[:2]])
@pytest.mark.parametrize("flags",[(),("tl_flag",),("p_flag","tl_flag")])
def test_actual_session_selected_query_order_and_numeric_parity(resource_registry,resource,flags,monkeypatch):
    from types import SimpleNamespace
    from epw_climate_analyzer.source_parity_longterm_hotfix import (
        _install_quality_flag_query_selector, QUALITY_FLAG_SELECTION_KEY,
    )
    meta=metadata(resource)
    meta["parameters"].append({"name":"p_flag","long_name":"p_flag","unit":"code"})
    station=geo.parse_stations(meta)[0]
    mapping=geo.supported_parameter_mapping(meta,resource_id=resource)
    variables=("dry_bulb_temperature_c","global_horizontal_radiation_wh_m2","atmospheric_station_pressure_pa")
    physical=("tl","cglo","p")
    state={QUALITY_FLAG_SELECTION_KEY:{"resource_id":resource,"flags":flags}}
    parity=SimpleNamespace(st=SimpleNamespace(session_state=state))
    monkeypatch.setattr(geo,"provider_parameters_with_quality_flags",geo.provider_parameters_with_quality_flags)
    _install_quality_flag_query_selector(parity)
    select=lambda names: parity.provider_parameters_with_quality_flags(meta,names,resource_id=resource)
    assert select(physical)==physical+flags
    start=pd.Timestamp("2024-01-01T00:00:00Z")
    end=pd.Timestamp("2024-01-01T23:59:00Z")
    step="10min" if resource=="klima-v2-10min" else "h"
    stamps=[t.isoformat() for t in pd.date_range(start,periods=3,freq=step)]
    data=payload("00044",stamps,{"tl":[None,7.,8.],"cglo":[None,360.,600.],
                "p":[None,990.,995.],"tl_flag":[None,10,10],"p_flag":[None,20,20]})
    with patch.object(geo,"_bounded_get_json",return_value=data) as transfer:
        candidate=load_candidate(resource_id=resource,station=station,start=start,end=end,
                                 metadata=meta,canonical_variables=variables,supported_mapping=mapping,
                                 query_selector=select)
        candidate_queries=[call.kwargs["params"] for call in transfer.call_args_list]
    with patch.object(geo,"_bounded_get_json",return_value=data) as transfer:
        legacy=trim_empty_measured_edges(geo.fetch_station_dataset(station=station,start=start,end=end,
                  resource_id=resource,metadata=meta,canonical_variables=variables))
        legacy_queries=[call.kwargs["params"] for call in transfer.call_args_list]
    assert candidate_queries==legacy_queries
    assert candidate_queries[0]["parameters"]==",".join(physical+flags)
    assert_parity(candidate,legacy)
    for field in candidate.data.attrs[RECEIPT_ATTR]["fields"]:
        expected=field["native_id"]+"_flag" in flags
        assert (field["quality_column"] is not None)==expected


@pytest.mark.parametrize("committed",[
    ("tl","cglo","p","tl_flag","tl_flag"),
    ("tl","cglo","p"),
    ("tl","cglo","p","p_flag"),
    ("cglo","tl","p","tl_flag"),
])
def test_invalid_committed_sequence_rejected_before_transport(resource_registry,committed):
    from epw_climate_analyzer.provider_contract import ObservationRequest, StationKey
    key=COLLECTIONS[0]
    meta=metadata(key.collection)
    adapter=GeoSphereAdapter(metadata_loader=lambda **kwargs:meta,
                             committed_query_parameters=committed)
    req=ObservationRequest(StationKey(key,"00044"),("tl","cglo","p"),
            pd.Timestamp("2024-01-01T00:00Z").to_pydatetime(),
            pd.Timestamp("2024-01-02T00:00Z").to_pydatetime(),("tl_flag",))
    with patch.object(geo,"fetch_station_provider_frame") as transport:
        with pytest.raises(ValueError,match="Committed provider query"):
            adapter.fetch_bound(req)
        transport.assert_not_called()


def test_monthly_committed_order_must_match_native_loader(resource_registry):
    from epw_climate_analyzer.provider_contract import ObservationRequest, StationKey
    key=COLLECTIONS[2]
    meta=metadata(key.collection)
    adapter=GeoSphereAdapter(metadata_loader=lambda **kwargs:meta,
                             committed_query_parameters=("tl_mittel","tl_mittel_flag","rr"))
    req=ObservationRequest(StationKey(key,"00044"),("tl_mittel","rr"),
            pd.Timestamp("2024-01-01T00:00Z").to_pydatetime(),
            pd.Timestamp("2024-02-01T00:00Z").to_pydatetime(),("tl_mittel_flag",))
    with patch.object(monthly,"fetch_monthly_dataset") as transport:
        with pytest.raises(ValueError,match="Committed monthly query"):
            adapter.fetch_bound(req)
        transport.assert_not_called()
