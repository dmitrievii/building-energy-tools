"""Actual Streamlit widgets and source-router integration for H1."""
from dataclasses import replace
from hashlib import sha256
import unittest
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from epw_climate_analyzer import geosphere as geo
from epw_climate_analyzer import geosphere_station_year as source
from epw_climate_analyzer.engine.historical import json_bytes
from epw_climate_analyzer.engine.station_epw_admission import assess_station_year
from epw_climate_analyzer.station_year_ui import PRODUCT_KEY
from test_ige_h1_station_year import complete_inputs, metadata_fixture, replay_fixture

SCRIPT = '''
import streamlit as st
from epw_climate_analyzer.geosphere import GeoSphereStation
from epw_climate_analyzer.station_year_ui import render_station_year
station = GeoSphereStation("12345", "Synthetic fixture", 47.5, 14.2, 400.,
    valid_from="2000-01-01T00:00:00+00:00", valid_to="2100-12-31T00:00:00+00:00")
render_station_year(st, station, {"start_time": "1880-04-01T00:00:00+00:00"})
'''


class StationYearUITests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        request, packet = replay_fixture()
        cls.refused = source.run_station_year(request, source_packet=packet,
                                             expected_sha256=sha256(packet).hexdigest())

    def setUp(self):
        for target in ("socket.socket.connect", "socket.socket.connect_ex"):
            guard = patch(target, side_effect=AssertionError("H1_UI_NO_NETWORK"))
            guard.start(); self.addCleanup(guard.stop)

    def app(self):
        app = AppTest.from_string(SCRIPT, default_timeout=45).run()
        app.number_input(key="ige_h1_year_12345").set_value(2023).run()
        self.clean(app)
        return app

    def clean(self, app):
        self.assertEqual([e.message for e in app.exception], [])
        self.assertEqual([e.value for e in app.error], [])

    def test_editing_year_and_rerendering_do_not_acquire_measurements(self):
        with patch("epw_climate_analyzer.station_year_ui.run_station_year") as run:
            app = self.app()
            app.number_input(key="ige_h1_year_12345").set_value(2024).run()
            app.run(); self.clean(app)
            run.assert_not_called()
            self.assertEqual(len(app.download_button), 0)

    def test_refused_year_still_has_coverage_sources_and_full_gap_downloads(self):
        with patch("epw_climate_analyzer.station_year_ui.run_station_year", return_value=self.refused) as run:
            app = self.app()
            app.button(key="ige_h1_load_year").click().run(); self.clean(app)
            self.assertEqual(run.call_count, 1)
            self.assertEqual(run.call_args.args[0], self.refused.request)
            self.assertTrue(any("cannot be formed" in e.value for e in app.warning))
            self.assertEqual(len(app.download_button), 3)
            self.assertTrue(all(item.proto.url for item in app.download_button))
            self.assertNotIn("ige_h1_download_epw", [item.key for item in app.download_button])
            app.run(); self.clean(app)
            self.assertEqual(run.call_count, 1)

    def test_failed_new_request_keeps_old_report_and_marks_its_station_year(self):
        app = self.app()
        with patch("epw_climate_analyzer.station_year_ui.run_station_year", return_value=self.refused):
            app.button(key="ige_h1_load_year").click().run(); self.clean(app)
        previous = app.session_state[PRODUCT_KEY]
        with patch("epw_climate_analyzer.station_year_ui.run_station_year", side_effect=TimeoutError("metadata timeout")) as run:
            app.number_input(key="ige_h1_year_12345").set_value(2024).run()
            self.assertTrue(any("previous station/year" in e.value for e in app.warning))
            run.assert_not_called()
            app.button(key="ige_h1_load_year").click().run()
            self.assertEqual(len(app.exception), 0)
            self.assertTrue(any("metadata timeout" in e.value for e in app.error))
            self.assertIs(app.session_state[PRODUCT_KEY], previous)
            self.assertEqual(len(app.download_button), 3)

    def test_only_an_admitted_product_exposes_epw_download(self):
        r, l, f, fields = complete_inputs()
        a = assess_station_year(r, l, f, fields, source_id="SYNTHETIC_TEST")
        report = {**a.report, "additional_source_fields": []}
        files = {"climate.epw": a.epw, "admission.json": json_bytes(report), "missing_hours.csv.gz": b"fixture"}
        product = source.StationYearProduct(r, report, files, source._zip(files))
        with patch("epw_climate_analyzer.station_year_ui.run_station_year", return_value=product):
            app = self.app()
            app.button(key="ige_h1_load_year").click().run(); self.clean(app)
            self.assertIn("ige_h1_download_epw", [item.key for item in app.download_button])
            self.assertEqual(len(app.download_button), 4)

    def test_station_metadata_end_does_not_block_explicit_later_year_request(self):
        script = SCRIPT.replace("2000-01-01", "1911-01-01").replace("2100-12-31", "2005-01-31")
        with patch("epw_climate_analyzer.station_year_ui.run_station_year", return_value=self.refused) as run:
            app = AppTest.from_string(script, default_timeout=45).run()
            self.clean(app)
            app.number_input(key="ige_h1_year_12345").set_value(2025).run()
            self.clean(app)
            self.assertEqual(app.number_input(key="ige_h1_year_12345").value, 2025)
            self.assertTrue(any("outside this station record" in e.value for e in app.warning))
            run.assert_not_called()
            app.button(key="ige_h1_load_year").click().run()
            self.clean(app)
            self.assertEqual(run.call_args.args[0].year, 2025)

    def test_real_app_hourly_source_routes_to_same_annual_tool_in_service(self):
        self._assert_real_app_hourly_station_year(persistent=False)

    def test_real_app_persistent_hourly_source_routes_to_same_annual_tool_in_service(self):
        self._assert_real_app_hourly_station_year(persistent=True)

    def _assert_real_app_hourly_station_year(self, *, persistent):
        from pathlib import Path
        from contextlib import ExitStack
        from tempfile import TemporaryDirectory
        import os
        import streamlit as st
        from epw_climate_analyzer import measured_integration as integration
        from epw_climate_analyzer import measured_public_cache as cache
        from epw_climate_analyzer.temporal_contract import Resolution
        st.cache_data.clear()
        metadata = metadata_fixture()
        hourly = next(k for k in integration.AT_KEYS if k.resolution == Resolution.HOURLY)

        def hourly_metadata(key):
            if key != hourly:
                raise ValueError("Only hourly metadata in this offline fixture")
            return metadata

        snapshot = cache.build_snapshot(
            at_loader=lambda: integration.at_catalogue(loader=hourly_metadata),
            de_loader=lambda: (None, None, {}),
            swiss_loader=lambda: ({}, {}, {}),
        )
        from epw_climate_analyzer import measured_startup as startup
        with ExitStack() as stack:
            stack.enter_context(patch.dict(os.environ, {
                "IGE_R235_MEASURED": "1", "IGE_R236_STARTUP": "1" if persistent else "0",
            }))
            if persistent:
                target = Path(stack.enter_context(TemporaryDirectory())) / "measured.sqlite"
                startup.write_snapshot(target, snapshot, require_complete=False)
                stack.enter_context(patch("epw_climate_analyzer.measured_startup.path", return_value=target))
                stack.enter_context(patch("epw_climate_analyzer.measured_startup.seed_path",
                                          return_value=target.with_name("no-bundled-fixture.sqlite")))
                # This intentionally partial offline fixture must not start a live refresh.
                stack.enter_context(patch("epw_climate_analyzer.measured_startup.request_refresh", return_value=False))
                stack.enter_context(patch("epw_climate_analyzer.measured_public_cache.get_snapshot",
                                          side_effect=AssertionError("Persistent route fell back to legacy cache")))
            else:
                stack.enter_context(patch("epw_climate_analyzer.measured_public_cache.get_snapshot",
                                          return_value=(snapshot, {})))
            stack.enter_context(patch("streamlit_folium.st_folium", return_value={}))
            # Service resolves hourly metadata only after explicit audit opening.
            audit_metadata = stack.enter_context(patch(
                "epw_climate_analyzer.measured_integration.at_metadata", side_effect=hourly_metadata))
            run = stack.enter_context(patch("epw_climate_analyzer.station_year_ui.run_station_year",
                                             return_value=self.refused))
            app = AppTest.from_file(Path(__file__).resolve().parents[1] / "app.py", default_timeout=60).run()
            app.radio(key="climate_source_mode__i18n_en").set_value("GeoSphere Austria").run()
            self.clean(app)
            self.assertEqual(app.session_state["climate_source_mode"], "GeoSphere Austria")
            resolution_key = "r235_at_12345_resolution"
            app.selectbox(key=resolution_key + "__i18n_en").set_value(hourly).run()
            self.clean(app)
            self.assertEqual(app.session_state[resolution_key], hourly)
            self.assertEqual(app.session_state[resolution_key].collection, "klima-v2-1h")
            self.assertNotIn("_geosphere_resource_selector_widget_v1", [w.key for w in app.selectbox])
            self.assertEqual(app.session_state["geosphere_selected_station_id"], "12345")
            ordinary_prefix = "r235_at_12345_klima-v2-1h"
            self.assertEqual(app.session_state[ordinary_prefix + "_quality_flags"], [])
            self.assertNotIn("ige_h1_year_12345", [w.key for w in app.number_input])
            self.assertNotIn("ige_h1_load_year", [w.key for w in app.button])
            run.assert_not_called()
            audit_metadata.assert_not_called()
            app.button(key="_r219_service_button").click().run(); self.clean(app)
            self.assertNotIn("ige_h1_year_12345", [w.key for w in app.number_input])
            run.assert_not_called()
            audit_metadata.assert_not_called()
            app.checkbox(key="_r244c_open_station_audit").check().run(); self.clean(app)
            audit_metadata.assert_called_with(hourly)
            app.number_input(key="ige_h1_year_12345").set_value(2023).run(); self.clean(app)
            run.assert_not_called()
            app.button(key="ige_h1_load_year").click().run(); self.clean(app)
            self.assertEqual(run.call_count, 1)
            self.assertEqual(run.call_args.args[0], self.refused.request)
            self.assertEqual(len(app.download_button), 3)
            self.assertNotIn("ige_h1_download_epw", [item.key for item in app.download_button])
            app.run(); self.clean(app)
            self.assertEqual(run.call_count, 1)
            app.button(key="_r219_service_back").click().run(); self.clean(app)
            self.assertNotIn("ige_h1_year_12345", [w.key for w in app.number_input])
            self.assertNotIn("ige_h1_load_year", [w.key for w in app.button])
            self.assertEqual(app.session_state[ordinary_prefix + "_quality_flags"], [])
            self.assertEqual(app.session_state["geosphere_selected_station_id"], "12345")
            self.assertEqual(app.session_state[resolution_key], hourly)
            self.assertEqual(run.call_count, 1)
