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

    def app(self, historical=False, active=False, quick=False):
        app=AppTest.from_file(APP,default_timeout=60).run()
        if historical: app.session_state["ige_engine_completed_product"]=self.historical
        if active: app.session_state["active_climate_file"]=ClimateFilePayload("synthetic.epw",self.epw,"SYNTHETIC TEST")
        if active:
            app.run()
            navigate_app(app,"Climate File Source")
        app.radio(key="climate_source_mode__i18n_en").set_value("Generate climate").run()
        assert app.session_state["climate_source_mode"] == "Generate climate"
        app.radio(key="ige_climate_task__i18n_en").set_value("Future climate from selected base").run()
        if not quick: app.radio(key="ige_f27_mode").set_value("Advanced").run()
        self.clean(app);return app

    def test_f27_quick_default_no_unverified_coverage(self):
        from unittest.mock import patch
        from epw_climate_analyzer.engine.f27_tiles import CoverageMissing
        with patch("epw_climate_analyzer.future_quick_ui.point",side_effect=CoverageMissing("NO COVERAGE")):
            app=self.app(active=True,quick=True)
            self.assertEqual(app.radio(key="ige_f27_mode").value,"Quick")
            self.assertTrue(app.button(key="ige_f27_build").disabled)
            app.radio(key="ige_f27_mode").set_value("Advanced").run()
            self.clean(app)
            self.assertIsNotNone(app.button(key="ige_f1_build"))

    def test_f27_quick_exact_graz_explore_with_synthetic_signal(self):
        from test_ige_f26_hf1 import original
        self.epw=original()
        def fixture(site,scenario,period):
            return {"site":site,"scenario":scenario,"future_window":[2041,2060],
                    "reference_window":[1995,2014],"delta_K":[2.0]*12,"grid_cell":[46.5,15.5],
                    "source":"SYNTHETIC TEST ONLY","complete_cells":1,"grid_cells":64800,
                    "provenance":{"model":"SYNTHETIC"}}
        with patch("epw_climate_analyzer.future_quick_ui.point",side_effect=fixture):
            app=self.app(active=True,quick=True)
            self.assertFalse(app.button(key="ige_f27_build").disabled)
            app.button(key="ige_f27_build").click().run();self.clean(app)
            self.assertEqual(len(app.download_button),4)
            app.button(key="ige_f27_explore").click().run();self.clean(app)
            product=app.session_state["ige_engine_completed_product"]
            self.assertEqual(product.report["product_kind"],"F27_QUICK_FUTURE")
            self.assertEqual(len(product.dataset.data),8760)
            self.assertEqual(product.files["source_packets/selected_base.epw"],original())

    def test_f27_generated_comparison_navigation_and_original_pair(self):
        from test_ige_f26_hf1 import original
        from epw_climate_analyzer.engine.f1_base import admit_uploaded_epw
        from epw_climate_analyzer.future_quick import run_quick
        from epw_climate_analyzer import universal_comparison as unified
        base=admit_uploaded_epw(original(),calendar_kind="REPRESENTATIVE_YEAR")
        signal={"site":base.identity["signal_site"],"scenario":"ssp245","future_window":[2041,2060],
                "reference_window":[1995,2014],"delta_K":[2.0]*12,"grid_cell":[46.5,15.5],
                "source":"SYNTHETIC TEST ONLY","complete_cells":1,"grid_cells":64800,
                "provenance":{"model":"SYNTHETIC"}}
        product=run_quick(base,signal)
        state={"ige_engine_completed_product":product}
        self.assertTrue(unified.navigation_available(state,None,product.dataset))
        self.assertFalse(unified.navigation_available({},None,product.dataset))
        unified.add_generated(state,product.dataset)
        unified.add_generated(state,product.dataset)
        self.assertEqual(len(state["comparison_climate_payloads"]),2)
        self.assertEqual(state["comparison_climate_payloads"][0]["payload"],original())
        self.assertEqual(state["comparison_climate_payloads"][1]["payload"],product.files["climate.epw"])
        app=AppTest.from_file(APP,default_timeout=60).run()
        app.session_state["ige_engine_completed_product"]=product
        app.session_state["active_canonical_climate"]=product.dataset
        app.run();self.clean(app)
        navigate_app(app,"Compare Climates");self.clean(app)
        app.button(key="ige_generated_compare_add").click().run();self.clean(app)
        self.assertEqual(len(app.session_state["comparison_climate_payloads"]),2)
        self.assertIs(app.session_state["active_canonical_climate"],product.dataset)

    def test_empty_workspace_cannot_generate_arbitrary_future(self):
        with patch("epw_climate_analyzer.future_selected_ui.run_selected_future") as run:
            app=self.app()
            self.assertTrue(app.button(key="ige_f1_build").disabled)
            self.assertEqual(len(app.selectbox(key="ige_f1_base_choice").options),1)
            app.run();run.assert_not_called()

    def test_completed_background_supplies_identity_without_fixed_city_choices(self):
        with patch("epw_climate_analyzer.future_selected_ui.run_selected_future") as run:
            app=self.app(historical=True)
            self.assertFalse(app.button(key="ige_f1_build").disabled)
            self.assertNotIn("ige_f1_reference_mode",[x.key for x in app.selectbox])
            self.assertEqual(app.selectbox(key="ige_f1_base_choice").value,self.historical.report["engine_EPW_sha256"])
            self.assertTrue(any("complete index coverage (33 annual tiles)" in x.value for x in app.caption))
            app.number_input(key="ige_f22_target_year").set_value(2060).run()
            run.assert_not_called()

    def test_real_station_point_offers_automatic_reference_without_manual_epw(self):
        from test_ige_f1_point_reference import retained_point
        from epw_climate_analyzer.future_point_reference import POINT_MODE
        app = self.app()
        point = retained_point()
        app.session_state["ige_s1_point_product"] = point
        app.run(); self.clean(app)
        app.selectbox(key="ige_f1_base_choice").set_value(point.report["EPW_sha256"]).run()
        self.assertNotIn("ige_f1_reference_mode",[x.key for x in app.selectbox])
        self.assertNotIn("ige_f1_period_evidence",[x.key for x in app.text_input])
        self.assertFalse(app.button(key="ige_f1_build").disabled)
        with patch("epw_climate_analyzer.future_selected_ui.run_selected_future",
                   side_effect=ValueError("F1_POINT_REFERENCE_YEAR_BLOCKED 2002: incomplete donor")) as run:
            app.button(key="ige_f1_build").click().run(); self.clean(app)
            self.assertEqual(run.call_args.kwargs["reference_mode"], POINT_MODE)
            self.assertTrue(any("Every year must pass" in err.value for err in app.error))
            self.assertEqual(len(app.download_button), 0)

    def test_active_epw_requires_source_and_period_admission(self):
        with patch("epw_climate_analyzer.future_selected_ui.run_selected_future") as run:
            app=self.app(active=True)
            self.assertTrue(app.button(key="ige_f1_build").disabled)
            self.assertTrue(app.button(key="ige_f1_build").disabled)
            self.clean(app);self.assertTrue(app.button(key="ige_f1_build").disabled)
            self.assertNotIn("ige_f1_period_evidence",[x.key for x in app.text_input])
            run.assert_not_called()

    def test_actual_year_needs_separate_reference_without_auto_relabelling(self):
        with patch("epw_climate_analyzer.future_selected_ui.run_selected_future") as run:
            app=self.app(active=True)
            app.selectbox(key="ige_f1_calendar").set_value("Actual observed year").run()
            self.assertTrue(app.button(key="ige_f1_build").disabled)
            self.assertNotIn("ige_f1_reference_mode",[x.key for x in app.selectbox])
            self.assertNotIn("ige_f1_period_evidence",[x.key for x in app.text_input])
            run.assert_not_called()

    def test_f26_documented_graz_period_and_real_rain_admission(self):
        from test_ige_f26_hf1 import original
        self.epw=original()
        app=self.app(active=True)
        self.assertTrue(any("2004–2018" in x.value for x in app.caption))
        self.assertFalse(app.button(key="ige_f1_build").disabled)
        self.assertFalse({"ige_f1_source_assumptions","ige_f1_liquid_proxy"} & {x.key for x in app.checkbox})

    def test_f26_automatic_reference_build_uses_documented_period(self):
        from test_ige_f26_hf1 import original
        self.epw=original()
        with patch("epw_climate_analyzer.future_selected_ui.run_selected_future",return_value=self.future) as run:
            app=self.app(active=True)
            self.clean(app)
            self.assertFalse(app.button(key="ige_f1_build").disabled)
            app.button(key="ige_f1_build").click().run();self.clean(app)
            self.assertEqual(run.call_args.args[1].reference_window,(2004,2018))
            self.assertEqual(run.call_args.kwargs["reference_mode"],"REPRESENTATIVE_BASE")
            self.assertTrue(run.call_args.kwargs["allow_liquid_precipitation_proxy"])
            self.assertEqual(run.call_args.args[0].epw,original())
            self.assertEqual(run.call_args.args[0].identity["rain_period_admission"]["positive_zero_period_rows"],265)

    def test_build_has_downloads_and_edits_or_failure_preserve_previous_product(self):
        app=self.app(historical=True)
        with patch("epw_climate_analyzer.future_selected_ui.run_selected_future",return_value=self.future) as run:
            app.button(key="ige_f1_build").click().run();self.clean(app)
            run.assert_called_once();self.assertEqual(run.call_args.args[0].sha256,self.historical.report["engine_EPW_sha256"])
            self.assertEqual(run.call_args.kwargs["reference_mode"],"BACKGROUND_REFERENCE")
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
        self.assertTrue(app.button(key="ige_f1_build").disabled)


if __name__ == "__main__": unittest.main()

