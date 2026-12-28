"""Offline cross-network regression: raw DWD archives, strict QC and replay."""
from dataclasses import replace
from hashlib import sha256
import io
import zipfile
import unittest

import pandas as pd

from epw_climate_analyzer import cross_provider_stations as net
from epw_climate_analyzer.engine.point_interpolation import PointRequest, T, P, RH, E, qualify_donor
from epw_climate_analyzer.point_interpolation import _source_inputs, _replay_donors


def request():
    return PointRequest(48., 12., 500., "test elevation", 2024, 60,
                        assume_buck_water=True, allow_nominal_height_proxy=True)


def raw_fixture(req, *, bad_qc=False, missing=False):
    meta = b"00001 20000101 20251231 500 48.01 12.01 Test Station  Bavaria\n"
    name = "10minutenwerte_TU_00001_20230101_20251231_hist.zip"
    index = f'<a href="{name}">{name}</a>'.encode()
    records = ["STATIONS_ID;MESS_DATUM;QN;PP_10;TT_10;RF_10"]
    for i, t in enumerate(req.utc_starts + pd.Timedelta(hours=1)):
        if missing and i == 100:
            continue
        records.append(f"1;{t:%Y%m%d%H%M};{1 if bad_qc and i == 100 else 10};950;12;65")
    raw = io.BytesIO()
    with zipfile.ZipFile(raw,"w") as archive:
        archive.writestr("produkt_test.txt","\n".join(records))
    return {"dwd.catalog.txt":meta, "dwd.index.html":index}, net._zip({"archive_00.zip":raw.getvalue()})


def check_dwd_leap_year_endpoint_pressure_and_replay():
    req = request()
    files, body = raw_fixture(req)
    donor = net._dwd_donor(req,"00001",body,files)
    assert donor.station_id == "dwd:00001"
    assert donor.data.index.equals(req.utc_starts)
    assert len(donor.data) == 8784
    assert donor.data[P].eq(95000).all()
    assert donor.data[T].eq(12).all() and donor.data[RH].eq(65).all()
    assert donor.data[E].gt(0).all()
    assert qualify_donor(req,donor)["eligible"]
    files["station_00.sources.zip"] = body
    packet = _source_inputs(req,net.MODE,[{"station_id":"dwd:00001","file":"station_00.sources.zip"}],files)
    replayed, _ = _replay_donors(req,packet,sha256(packet).hexdigest())
    pd.testing.assert_frame_equal(replayed[0].data, donor.data)
    assert replayed[0].source_sha256 == donor.source_sha256


def check_dwd_bad_qc_and_missing_endpoint_refuse_annual_admission():
    req = request()
    for options in ({"bad_qc":True},{"missing":True}):
        files, body = raw_fixture(req,**options)
        donor = net._dwd_donor(req,"00001",body,files)
        assert not qualify_donor(req,donor)["eligible"]
        assert any("DWD_CORE_NOT_ADMITTED" in reason for reason in donor.blockers)


def check_discovery_uses_cross_border_distance_and_qualified_ids():
    req = request()
    candidates = [net._candidate(req,p,"00001",p,48.01,12.01,500)
                  for p in ("geosphere","dwd","meteoswiss:smn")]
    assert len({v["station_id"] for v in candidates}) == 3
    assert all(v["reason"] is None for v in candidates)
    assert net._candidate(req,"dwd","00002","outside",52.,12.,500) is None
    excluded = replace(req,excluded_station_id="dwd:00001")
    assert net._candidate(excluded,"dwd","00001","target",48.01,12.01,500)["reason"] == "TARGET_STATION_EXCLUDED"
    assert net._candidate(excluded,"geosphere","00001","other",48.01,12.01,500)["reason"] is None


def check_packet_rejects_wrong_hash_and_identity():
    req = request()
    files, body = raw_fixture(req)
    files["station_00.sources.zip"] = body
    packet = _source_inputs(req,net.MODE,[{"station_id":"dwd:00002","file":"station_00.sources.zip"}],files)
    for digest in ("0"*64,sha256(packet).hexdigest()):
        try:
            _replay_donors(req,packet,digest)
        except ValueError:
            pass
        else:
            raise AssertionError("incorrect source identity admitted")


def check_mixed_networks_use_shared_equations_and_no_grid_fallback():
    from epw_climate_analyzer.engine.point_interpolation import interpolate_point
    req = request()
    files, body = raw_fixture(req)
    donor = net._dwd_donor(req,"00001",body,files)
    donors = [donor]
    for i, provider in enumerate(("geosphere","dwd","geosphere"),2):
        location = replace(donor.location,latitude=48.+i*.01,longitude=12.-i*.01)
        donors.append(replace(donor,station_id=f"{provider}:0000{i}",location=location,
            source_sha256=sha256(str(i).encode()).hexdigest(),
            source_kind=net.GEO_KIND if provider=="geosphere" else net.DWD_KIND))
    blocked = interpolate_point(req,donors[:3])
    assert blocked.report["status"] == "POINT_YEAR_BLOCKED"
    assert blocked.hourly.empty or not len(blocked.hourly.columns)
    result = interpolate_point(req,donors)
    assert result.report["status"] == "POINT_YEAR_COMPLETE_RESEARCH"
    assert set(result.report["selected_donors"]) == {d.station_id for d in donors}
    assert result.hourly.index.equals(req.utc_starts)
    assert result.hourly[T].sub(12).abs().max() < 1e-8
    assert result.hourly[P].sub(95000).abs().max() < 1e-8


def check_catalogue_provider_failure_does_not_hide_other_networks():
    from unittest.mock import patch
    from epw_climate_analyzer import meteoswiss_networks as swiss
    req = request()
    files, _ = raw_fixture(req)
    # GeoSphere is deliberately unavailable, DWD and Swiss remain visible.
    def get(url):
        return files["dwd.catalog.txt" if url==net.DWD_META else "dwd.index.html"]
    stations = pd.DataFrame([dict(station_id="TST",name="Swiss test",
        latitude=48.01,longitude=12.02,elevation_m=500)])
    with patch.object(net.geo,"fetch_metadata",side_effect=RuntimeError("provider offline")), \
         patch.object(net.dwd,"_get",side_effect=get), \
         patch.object(swiss,"collection_metadata",return_value=({"normalized_stations":stations},{})):
        originals, errors = {}, {}
        candidates = net._discover(req,originals,errors)
    by_id = {v["station_id"]:v for v in candidates}
    assert errors["geosphere"]=="provider offline"
    assert by_id["dwd:00001"]["reason"] is None
    assert by_id["meteoswiss:smn:TST"]["reason"]=="METEOSWISS_NATIVE_SAMPLE_QC_NOT_ESTABLISHED"


class CrossProviderTests(unittest.TestCase):
    def test_dwd_leap_year_endpoint_pressure_and_replay(self):
        check_dwd_leap_year_endpoint_pressure_and_replay()
    def test_dwd_bad_qc_and_missing_endpoint_refuse_annual_admission(self):
        check_dwd_bad_qc_and_missing_endpoint_refuse_annual_admission()
    def test_discovery_uses_cross_border_distance_and_qualified_ids(self):
        check_discovery_uses_cross_border_distance_and_qualified_ids()
    def test_packet_rejects_wrong_hash_and_identity(self):
        check_packet_rejects_wrong_hash_and_identity()
    def test_mixed_networks_use_shared_equations_and_no_grid_fallback(self):
        check_mixed_networks_use_shared_equations_and_no_grid_fallback()
    def test_catalogue_provider_failure_does_not_hide_other_networks(self):
        check_catalogue_provider_failure_does_not_hide_other_networks()
