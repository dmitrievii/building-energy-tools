"""Actual Streamlit source router and state changes, with offline product fixtures."""
from dataclasses import replace
from pathlib import Path
import json
import unittest
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from epw_climate_analyzer import location_picker as picker
from epw_climate_analyzer import point_interpolation as service
from epw_climate_analyzer.point_interpolation_ui import PRODUCT_KEY
from test_ige_s1_point_interpolation import epw_inputs

APP = Path(__file__).resolve().parents[1]/"app.py"


class S1UITests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.request, epws = epw_inputs()
        cls.complete = service.run_point_product(cls.request, mode="EPW", epws=epws, actual_year_confirmed=True)
        cls.blocked = service.run_point_product(cls.request, mode="EPW", epws=epws[:3], actual_year_confirmed=True)
        from epw_climate_analyzer.engine_application import run_historical_product, pilot_historical_request
        background = run_historical_product(pilot_historical_request())
        cls.composite = service.run_point_product(cls.request, mode="EPW", epws=epws, actual_year_confirmed=True,
                                                include_background=True, background_product=background)

    def setUp(self):
        for name in ("socket.socket.connect", "socket.socket.connect_ex"):
            p = patch(name, side_effect=AssertionError("S1_UI_OFFLINE")); p.start(); self.addCleanup(p.stop)
        lookup = patch("epw_climate_analyzer.site_elevation.lookup_elevation", side_effect=ValueError("OFFLINE"))
        lookup.start(); self.addCleanup(lookup.stop)
        p = patch("epw_climate_analyzer.location_picker.render_location_map")
        self.map = p.start(); self.addCleanup(p.stop)
        p = patch("epw_climate_analyzer.climate_maps.station_location_markers", return_value=[
            {"latitude": 47.1, "longitude": 15.4, "station_id": "TEST", "selected": False,
             "label": "Test metadata station", "detail": "Year completeness unchecked"}])
        self.locations = p.start(); self.addCleanup(p.stop)

    def clean(self, app):
        self.assertEqual([e.message for e in app.exception], [])
        self.assertEqual([e.value for e in app.error], [])

    def app(self):
        app = AppTest.from_file(APP, default_timeout=60).run()
        app.radio(key="climate_source_mode__i18n_en").set_value("Generate climate").run()
        assert app.session_state["climate_source_mode"] == "Generate climate"
        app.selectbox(key="ige_s2_historical_method").set_value("Measured station interpolation").run()
        assert app.session_state["ige_s2_historical_method"] == "Measured station interpolation"
        self.clean(app)
        return app

    def ready(self, app):
        app.number_input(key=picker.LATITUDE).set_value(self.request.latitude).run()
        app.number_input(key=picker.LONGITUDE).set_value(self.request.longitude).run()
        app.number_input(key=picker.HEIGHT).set_value(400.).run()
        app.session_state[picker.HEIGHT_REFERENCE] = self.request.elevation_reference
        app.text_input(key="ige_s2_label").set_value(self.request.label).run()
        self.clean(app)
        return app

    def test_deferred_network_discovery_and_enabled_build_without_method_checkboxes(self):
        with patch("epw_climate_analyzer.point_interpolation_ui.run_point_product") as run:
            app = self.app()
            self.assertTrue(app.button(key="ige_s1_build").disabled)
            self.ready(app)
            self.assertFalse(app.button(key="ige_s1_build").disabled)
            self.assertEqual(self.map.call_args.kwargs["sources"], [])
            self.assertTrue({"ige_s1_phase", "ige_s1_height_proxy", "ige_s1_background"}.isdisjoint({x.key for x in app.checkbox}))
            self.assertEqual(self.map.call_args.kwargs["purpose"], "historical")
            self.assertTrue(any("used in temperature" in e.value for e in app.info))
            app.run(); run.assert_not_called()
            self.locations.assert_not_called()

    def test_point_move_clears_height_and_requires_a_new_reference(self):
        with patch("epw_climate_analyzer.point_interpolation_ui.run_point_product") as run:
            app = self.ready(self.app())
            app.number_input(key=picker.LATITUDE).set_value(48.).run()
            self.assertIsNone(app.number_input(key=picker.HEIGHT).value)
            self.assertTrue(app.button(key="ige_s1_build").disabled)
            self.assertEqual(app.session_state[picker.HEIGHT_REFERENCE], "")
            run.assert_not_called()

    def test_core_only_downloads_do_not_offer_epw(self):
        with patch("epw_climate_analyzer.point_interpolation_ui.run_point_product", return_value=self.complete) as run:
            app = self.ready(self.app())
            app.checkbox(key="ige_s1_core_only").check().run()
            app.button(key="ige_s1_build").click().run(); self.clean(app)
            self.assertEqual(run.call_count, 1)
            self.assertEqual(run.call_args.args[0], self.request)
            self.assertEqual(run.call_args.kwargs["mode"],"MEASURED_NETWORKS")
            self.assertFalse(run.call_args.kwargs["include_background"])
            self.assertEqual(len(app.download_button), 3)
            monthly = app.dataframe[0].value
            self.assertEqual(len(monthly), 12)
            self.assertEqual(set(monthly.index.year), {self.request.year})
            self.assertEqual(list(monthly.index.month), list(range(1, 13)))
            self.assertNotIn("ige_s1_download_epw", [d.key for d in app.download_button])
            app.run(); run.assert_called_once()

    def test_failed_donor_admission_displays_report_without_epw_or_fake_success(self):
        with patch("epw_climate_analyzer.point_interpolation_ui.run_point_product", return_value=self.blocked):
            app = self.ready(self.app()); app.button(key="ige_s1_build").click().run(); self.clean(app)
            self.assertTrue(any("cannot be reconstructed" in e.value for e in app.warning))
            self.assertEqual(len(app.download_button), 3)
            self.assertEqual(len(app.success), 0)

    def test_station_coverage_counts_are_visible_without_promoting_an_incomplete_year(self):
        report = {**self.blocked.report, "station_core_coverage": [{
            "station_name": "Synthetic coverage fixture", "year": 2023, "expected_hours": 8760,
            "T_admitted_hours": 8759, "RH_admitted_hours": 8760, "p_admitted_hours": 0,
            "donor_admitted": False, "blocker_types": ["MISSING_OBSERVATIONS_T", "NO_MEASUREMENTS_p"]}]}
        product = replace(self.blocked, report=report)
        with patch("epw_climate_analyzer.point_interpolation_ui.run_point_product", return_value=product):
            app = self.ready(self.app());app.button(key="ige_s1_build").click().run();self.clean(app)
            table = app.dataframe[-1].value
            self.assertEqual(table.loc[0, "Temperature hours"], 8759)
            self.assertEqual(table.loc[0, "Pressure hours"], 0)
            self.assertIn("No pressure observations", table.loc[0, "Coverage blockers"])
            self.assertTrue(any("Station-year coverage" == h.value for h in app.subheader))
            self.assertNotIn("ige_s1_download_epw", [d.key for d in app.download_button])

    def test_original_real_station_point_offers_epw_and_displays_actual_core_counts(self):
        research = APP.parents[2] / "research/ige_cmip6"
        c = json.loads((research / "at_station_usability_20261102.json").read_bytes())
        from epw_climate_analyzer.engine.point_interpolation import PointRequest
        product = service.run_point_product(PointRequest(**c["request"]),
            input_packet=(research/c["inputs"]["file"]).read_bytes(), expected_sha256=c["inputs"]["sha256"],
            include_background=True, background_packet=(research/c["background"]["file"]).read_bytes(),
            background_sha256=c["background"]["sha256"])
        with patch("epw_climate_analyzer.point_interpolation_ui.run_point_product", return_value=product) as run:
            app = self.app()
            for key, value in ((picker.LATITUDE, product.request.latitude),
                               (picker.LONGITUDE, product.request.longitude),
                               (picker.HEIGHT, product.request.elevation_m)):
                app.number_input(key=key).set_value(value).run()
            app.session_state[picker.HEIGHT_REFERENCE] = product.request.elevation_reference
            app.number_input(key="ige_s2_year").set_value(2021).run()
            app.text_input(key="ige_s2_label").set_value(product.request.label).run()
            app.button(key="ige_s1_build").click().run();self.clean(app)
            self.assertEqual(run.call_args.args[0], product.request)
            self.assertIn("ige_s1_download_epw", [d.key for d in app.download_button])
            table = app.dataframe[-1].value
            self.assertEqual(len(table), 5)
            self.assertEqual(int(table["Donor admitted"].sum()), 4)
            self.assertEqual(table.loc[table["Station"] == "Graz Thalerhof Flughafen", "Temperature hours"].iloc[0], 8759)

    def test_only_complete_explicit_composite_exposes_epw_download(self):
        with patch("epw_climate_analyzer.point_interpolation_ui.run_point_product", return_value=self.composite) as run:
            app = self.ready(self.app())
            run.assert_not_called()
            app.button(key="ige_s1_build").click().run(); self.clean(app)
            self.assertTrue(run.call_args.kwargs["include_background"])
            self.assertEqual(len(app.download_button), 4)
            self.assertTrue(all(d.proto.url for d in app.download_button))
            self.assertTrue(any("gridded background" in e.value for e in app.caption))

    def test_provider_discovery_failure_keeps_report_and_no_grid_fallback(self):
        product = replace(self.blocked, report={**self.blocked.report,
            "source_mode":"MEASURED_NETWORKS", "provider_discovery_errors":{"dwd":"metadata timeout"},
            "provider_discovery_scope":["geosphere","dwd","meteoswiss:smn"]})
        with patch("epw_climate_analyzer.point_interpolation_ui.run_point_product", return_value=product) as run:
            app = self.ready(self.app())
            app.button(key="ige_s1_build").click().run();self.clean(app)
            self.assertTrue(any("metadata timeout" in w.value for w in app.warning))
            self.assertNotIn("ige_s1_download_epw", [d.key for d in app.download_button])
            self.assertFalse(app.button(key="ige_s1_build").disabled)
            app.button(key="ige_s1_build").click().run();self.clean(app)
            self.assertEqual(run.call_count, 2)

    def test_changed_elevation_cannot_show_old_donors_as_current_admitted_sources(self):
        with patch("epw_climate_analyzer.point_interpolation_ui.run_point_product", return_value=self.complete) as run:
            app = self.ready(self.app())
            app.button(key="ige_s1_build").click().run(); self.clean(app)
            self.assertEqual(sum(bool(m["selected"]) for m in self.map.call_args.kwargs["sources"]), 4)
            app.number_input(key=picker.HEIGHT).set_value(500.).run(); self.clean(app)
            self.assertFalse(any(m["selected"] for m in self.map.call_args.kwargs["sources"]))
            self.assertTrue(any("previous completed point" in w.value for w in app.warning))
            run.assert_called_once()

    def test_edits_and_failed_request_keep_previous_product_with_correct_label(self):
        app = self.ready(self.app())
        with patch("epw_climate_analyzer.point_interpolation_ui.run_point_product", return_value=self.complete):
            app.button(key="ige_s1_build").click().run(); self.clean(app)
        previous = app.session_state[PRODUCT_KEY]
        with patch("epw_climate_analyzer.point_interpolation_ui.run_point_product", side_effect=TimeoutError("source timeout")) as run:
            app.number_input(key="ige_s2_year").set_value(2024).run()
            run.assert_not_called()
            self.assertTrue(any("previous completed point" in e.value for e in app.warning))
            app.button(key="ige_s1_build").click().run()
            self.assertEqual(len(app.exception), 0)
            self.assertIs(app.session_state[PRODUCT_KEY], previous)
            self.assertEqual(len(app.download_button), 3)
            self.assertTrue(any("source timeout" in e.value for e in app.error))

    def test_epw_upload_preflight(self):
        from epw_climate_analyzer.point_interpolation_ui import epw_upload_ready
        from epw_climate_analyzer.point_interpolation import MAX_EPW_BYTES
        files = [(f"{i}.epw", bytes([i])) for i in range(1, 5)]
        self.assertTrue(epw_upload_ready(files, True))
        self.assertFalse(epw_upload_ready(files, False))
        self.assertFalse(epw_upload_ready(files[:3], True))
        self.assertFalse(epw_upload_ready([("copy.epw", b"x")]*4, True))
        self.assertFalse(epw_upload_ready(files+[("empty.epw", b"")], True))
        self.assertFalse(epw_upload_ready(files+[("large.epw", b"x"*(MAX_EPW_BYTES+1))], True))
        self.assertFalse(epw_upload_ready(files*6, True))

    def test_public_measured_mode_requires_no_donor_epw_upload(self):
        with patch("epw_climate_analyzer.point_interpolation_ui.run_point_product") as run:
            app = self.ready(self.app())
            self.assertEqual(app.selectbox(key="ige_s2_historical_method").options,
                             ["Grid background", "Measured station interpolation"])
            self.assertFalse(app.button(key="ige_s1_build").disabled)
            self.assertNotIn("ige_s1_actual_year", [x.key for x in app.checkbox])
            self.assertNotIn("ige_s1_epws", [x.key for x in app.get("file_uploader")])
            run.assert_not_called()


if __name__ == "__main__": unittest.main()
