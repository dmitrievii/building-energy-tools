"""Execute the real public Streamlit router; all weather requests forbidden."""
from pathlib import Path
from dataclasses import replace
import unittest
from r219_apptest_navigation import navigate_app
from unittest.mock import patch

from streamlit.testing.v1 import AppTest
from epw_climate_analyzer.climate_sources import ClimateFilePayload
from epw_climate_analyzer.engine_application import run_historical_product,pilot_historical_request
from epw_climate_analyzer.future_selected_ui import PRODUCT_KEY
from test_ige_f1_selected_future import synthetic_base

APP = Path(__file__).resolve().parents[1]/"app.py"


class F1UITests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from f1_replay_audit import replay_f1_example
        cls.historical = run_historical_product(pilot_historical_request())
        cls.future,_ = replay_f1_example()
        cls.epw = synthetic_base().epw

    def setUp(self):
        for name in ("socket.socket.connect","socket.socket.connect_ex"):
            p=patch(name,side_effect=AssertionError("F1_UI_NO_WEATHER_NETWORK"));p.start();self.addCleanup(p.stop)
        lookup=patch("epw_climate_analyzer.site_elevation.lookup_elevation",side_effect=ValueError("OFFLINE"));lookup.start();self.addCleanup(lookup.stop)
        p=patch("epw_climate_analyzer.location_picker.render_location_map");p.start();self.addCleanup(p.stop)

    def clean(self, app): self.assertEqual([e.message for e in app.exception],[])

    def app(self, historical=False, active=False):
        app=AppTest.from_file(APP,default_timeout=60).run()
        if historical: app.session_state["ige_engine_completed_product"]=self.historical
        if active: app.session_state["active_climate_file"]=ClimateFilePayload("synthetic.epw",self.epw,"SYNTHETIC TEST")
        if active:
            app.run()
            navigate_app(app,"Climate File Source")
        app.radio(key="climate_source_mode__i18n_en").set_value("Generate climate").run()
        assert app.session_state["climate_source_mode"] == "Generate climate"
        app.radio(key="ige_climate_task__i18n_en").set_value("Future climate from selected base").run()
        self.clean(app);return app

    def test_projection_window(self):
        from epw_climate_analyzer.future_selected_ui import projection_window
        self.assertEqual(projection_window(2050, 20), (2041, 2060))
        self.assertEqual(projection_window(2050, 10), (2046, 2055))
        self.assertEqual(projection_window(2050, 30), (2036, 2065))
        self.assertEqual(projection_window(2100, 20), (2081, 2100))
        self.assertEqual(projection_window(2015, 20), (2015, 2034))

    def test_empty_workspace_cannot_generate_arbitrary_future(self):
        with patch("epw_climate_analyzer.future_selected_ui.run_selected_future") as run:
            app=self.app()
            self.assertFalse(any(b.key == "ige_f1_build" for b in app.button))
            self.assertEqual(len(app.selectbox(key="ige_f1_base_choice").options),1)
            app.run();run.assert_not_called()

    def test_completed_background_supplies_identity_without_fixed_city_choices(self):
        with patch("epw_climate_analyzer.future_selected_ui.run_selected_future") as run:
            app=self.app(historical=True)
            self.assertFalse(app.button(key="ige_f1_build").disabled)
            self.assertFalse(any(s.key == "ige_f1_reference_mode" for s in app.selectbox))
            self.assertEqual(app.selectbox(key="ige_f1_base_choice").value,self.historical.report["engine_EPW_sha256"])
            app.checkbox(key="ige_f1_custom_future").check().run()
            app.number_input(key="ige_f1_future_first").set_value(2050).run()
            app.number_input(key="ige_f1_future_last").set_value(2069).run()
            run.assert_not_called()

    def test_real_station_point_offers_automatic_reference_without_manual_epw(self):
        from test_ige_f1_point_reference import retained_point
        from epw_climate_analyzer.future_point_reference import POINT_LABEL, POINT_GAP_LABEL, POINT_GAP_MODE
        app = self.app()
        point = retained_point()
        app.session_state["ige_s1_point_product"] = point
        app.run(); self.clean(app)
        app.selectbox(key="ige_f1_base_choice").set_value(point.report["EPW_sha256"]).run()
        self.assertIn(POINT_LABEL, app.selectbox(key="ige_f1_reference_mode").options)
        self.assertEqual(app.selectbox(key="ige_f1_reference_mode").value, POINT_GAP_LABEL)
        app.selectbox(key="ige_f1_reference_mode").set_value(POINT_LABEL).run()
        self.assertEqual(app.selectbox(key="ige_f1_reference_mode").value, POINT_LABEL)
        app.selectbox(key="ige_f1_reference_mode").set_value(POINT_GAP_LABEL).run()
        app.checkbox(key="ige_f1_liquid_proxy").uncheck().run()
        self.assertTrue(app.button(key="ige_f1_build").disabled)
        app.checkbox(key="ige_f1_liquid_proxy").check().run()
        self.assertFalse(app.button(key="ige_f1_build").disabled)
        with patch("epw_climate_analyzer.future_selected_ui.run_selected_future",
                   side_effect=ValueError("F1_POINT_REFERENCE_YEAR_BLOCKED 2002: incomplete donor")) as run:
            app.button(key="ige_f1_build").click().run(); self.clean(app)
            self.assertEqual(run.call_args.kwargs["reference_mode"], POINT_GAP_MODE)
            self.assertTrue(any("Every year must pass" in err.value for err in app.error))
            self.assertEqual(len(app.download_button), 0)

    def test_map_metadata_does_not_require_hourly_admission(self):
        from epw_climate_analyzer.future_selected_ui import _epw_map_location
        self.assertEqual(_epw_map_location(b"LOCATION,Test,,AT,TEST,123,47,15,1,350"), (47,15,350))
        for invalid in (b"", b"OTHER", b"LOCATION,Test,,AT,TEST,123,nan,15,1,350",
                        b"LOCATION,Test,,AT,TEST,123,91,15,1,350"):
            with self.assertRaises((ValueError, IndexError)):
                _epw_map_location(invalid)

    def test_active_epw_map_precedes_physical_admission(self):
        with patch("epw_climate_analyzer.climate_maps.render_source_map") as render:
            app = self.app(active=True)
            self.assertTrue(app.button(key="ige_f1_build").disabled)
            render.assert_called()
            key = render.call_args.kwargs["key"]
            app.checkbox(key="ige_f1_source_assumptions").check().run()
            self.clean(app)
            self.assertEqual(render.call_args.kwargs["key"], key)
            app.checkbox(key="ige_f1_source_assumptions").uncheck().run()
            self.assertEqual(render.call_args.kwargs["key"], key)
            self.assertTrue(app.button(key="ige_f1_build").disabled)

    def test_active_epw_requires_source_and_period_admission(self):
        with patch("epw_climate_analyzer.future_selected_ui.run_selected_future") as run:
            app=self.app(active=True)
            self.assertTrue(app.button(key="ige_f1_build").disabled)
            app.checkbox(key="ige_f1_source_assumptions").check().run()
            app.number_input(key="ige_f1_ref_first").set_value(2002).run()
            app.number_input(key="ige_f1_ref_last").set_value(2014).run()
            self.assertFalse(any(s.key == "ige_f1_reference_mode" for s in app.selectbox))
            self.assertFalse(app.button(key="ige_f1_build").disabled)
            self.assertFalse(any(t.key == "ige_f1_period_evidence" for t in app.text_input))
            app.checkbox(key="ige_f1_liquid_proxy").check().run()
            self.clean(app);self.assertFalse(app.button(key="ige_f1_build").disabled)
            run.assert_not_called()

    def test_actual_year_needs_separate_reference_without_auto_relabelling(self):
        with patch("epw_climate_analyzer.future_selected_ui.run_selected_future") as run:
            app=self.app(active=True)
            app.checkbox(key="ige_f1_source_assumptions").check().run()
            app.selectbox(key="ige_f1_calendar").set_value("Actual observed year").run()
            app.number_input(key="ige_f1_ref_first").set_value(2002).run()
            app.number_input(key="ige_f1_ref_last").set_value(2014).run()
            app.checkbox(key="ige_f1_liquid_proxy").check().run()
            self.assertTrue(app.button(key="ige_f1_build").disabled)
            self.assertNotIn("Same-chain multi-year background reference",app.selectbox(key="ige_f1_reference_mode").options)
            run.assert_not_called()

    def test_build_has_downloads_and_edits_or_failure_preserve_previous_product(self):
        app=self.app(historical=True)
        with patch("epw_climate_analyzer.future_selected_ui.run_selected_future",return_value=self.future) as run:
            app.button(key="ige_f1_build").click().run();self.clean(app)
            run.assert_called_once();self.assertEqual(run.call_args.args[0].sha256,self.historical.report["engine_EPW_sha256"])
        previous=app.session_state[PRODUCT_KEY]
        self.assertEqual(len(app.download_button),5)
        self.assertTrue(all(d.proto.url for d in app.download_button))
        with patch("epw_climate_analyzer.future_selected_ui.run_selected_future",side_effect=TimeoutError("NASA unavailable")) as run:
            app.selectbox(key="ige_f1_ssp").set_value("ssp585").run();run.assert_not_called()
            self.assertTrue(any("previous completed base" in w.value for w in app.warning))
            app.button(key="ige_f1_build").click().run();self.clean(app)
            self.assertIs(app.session_state[PRODUCT_KEY],previous)
            self.assertTrue(any("NASA unavailable" in e.value for e in app.error))

    def test_future_explore_uses_common_analysis_and_keeps_original_base_available(self):
        app=self.app(historical=True)
        with patch("epw_climate_analyzer.future_selected_ui.run_selected_future",return_value=self.future):
            app.button(key="ige_f1_build").click().run();self.clean(app)
            app.button(key="ige_f1_explore").click().run();self.clean(app)
        self.assertEqual(app.session_state["ige_engine_completed_product"].report["product_kind"],"F1_SELECTED_BASE_FUTURE")
        self.assertIn(self.historical.report["engine_EPW_sha256"],app.session_state["ige_f1_base_candidates"])

    def test_nasa_timeout_explains_recovery_and_exposes_a_working_retry(self):
        app = self.app(historical=True)
        with patch("epw_climate_analyzer.future_selected_ui.run_selected_future", side_effect=[
                RuntimeError("F1_SOURCE_UNAVAILABLE https://ds.nccs.nasa.gov/test timed out"), self.future]) as run:
            app.button(key="ige_f1_build").click().run(); self.clean(app)
            self.assertTrue(any("NASA's data service did not respond" in e.value for e in app.error))
            self.assertEqual(app.button(key="ige_f1_build").label, "Retry future climate from this base")
            self.assertFalse(app.button(key="ige_f1_build").disabled)
            app.button(key="ige_f1_build").click().run(); self.clean(app)
            self.assertEqual(run.call_count, 2)
            self.assertEqual(app.button(key="ige_f1_build").label, "Build future climate from this base")
            self.assertEqual(len(app.error), 0)
            self.assertEqual(len(app.download_button), 5)

    def test_source_packet_mode_needs_upload_and_matching_rebuild_reuses_original_packet(self):
        with patch("epw_climate_analyzer.future_selected_ui.run_selected_future",return_value=self.future) as run:
            app=self.app(historical=True)
            app.selectbox(key="ige_f1_nasa_source_mode").set_value("Use a saved original NASA source packet").run()
            self.assertTrue(app.button(key="ige_f1_build").disabled);run.assert_not_called()
            app.selectbox(key="ige_f1_nasa_source_mode").set_value("Acquire original data / reuse matching completed request").run()
            request = self.future.report["future_request"]
            app.checkbox(key="ige_f1_custom_future").check().run()
            app.number_input(key="ige_f1_future_first").set_value(request["future_window"][0]).run()
            app.number_input(key="ige_f1_future_last").set_value(request["future_window"][1]).run()
            app.number_input(key="ige_f1_ref_first").set_value(request["reference_window"][0]).run()
            app.number_input(key="ige_f1_ref_last").set_value(request["reference_window"][1]).run()
            app.selectbox(key="ige_f1_ssp").set_value(request["scenario"]).run()
            app.button(key="ige_f1_build").click().run();self.clean(app)
            self.assertIsNone(run.call_args.kwargs["nex_packet"])
            app.button(key="ige_f1_build").click().run();self.clean(app)
            self.assertEqual(run.call_args.kwargs["nex_packet"],self.future.files["source_packets/NASA_NEX_original.sources.zip"])

    def test_a_stored_base_rejected_by_f1_does_not_prevent_another_base_selection(self):
        invalid=replace(self.historical,files={**self.historical.files,"climate.epw":b"incomplete"})
        app=AppTest.from_file(APP,default_timeout=60).run()
        app.session_state["ige_engine_completed_product"]=invalid
        app.radio(key="climate_source_mode__i18n_en").set_value("Generate climate").run()
        assert app.session_state["climate_source_mode"] == "Generate climate"
        app.radio(key="ige_climate_task__i18n_en").set_value("Future climate from selected base").run();self.clean(app)
        self.assertTrue(any("not admitted for F1" in w.value for w in app.warning))
        self.assertFalse(any(b.key == "ige_f1_build" for b in app.button))


if __name__ == "__main__": unittest.main()
