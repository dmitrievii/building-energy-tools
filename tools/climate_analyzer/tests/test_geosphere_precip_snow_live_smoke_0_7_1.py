from __future__ import annotations

from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[3]
WORKFLOW = ROOT / ".github" / "workflows" / "climate-analyzer-geosphere-precip-snow-live-smoke.yml"
PROBE = ROOT / "deployment" / "geosphere_precip_snow_provider_probe.py"
BROWSER_ENTRY = ROOT / "deployment" / "geosphere_precip_snow_live_smoke.mjs"
BROWSER = ROOT / "deployment" / "pr83_precip_snow_live_smoke.mjs"
NATIVE = ROOT / "deployment" / "r248_native_geosphere_browser.mjs"
CORE_CI = ROOT / ".github" / "workflows" / "climate-analyzer-ci.yml"
DOC = ROOT / "tools" / "climate_analyzer" / "CLIMATE_CORE_0_7_1.md"


class GeoSpherePrecipSnowLiveSmoke071ContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.workflow = WORKFLOW.read_text(encoding="utf-8")
        cls.probe = PROBE.read_text(encoding="utf-8")
        cls.browser = BROWSER.read_text(encoding="utf-8")
        cls.entry = BROWSER_ENTRY.read_text(encoding="utf-8")
        cls.native = NATIVE.read_text(encoding="utf-8")
        cls.core_ci = CORE_CI.read_text(encoding="utf-8")
        cls.doc = DOC.read_text(encoding="utf-8")

    def test_provider_smoke_is_isolated_from_core_ci(self) -> None:
        self.assertIn("Climate Analyzer GeoSphere Precipitation Snow Live Smoke", self.workflow)
        self.assertIn("workflow_dispatch:", self.workflow)
        self.assertIn("schedule:", self.workflow)
        self.assertIn("branches:\n      - main", self.workflow)
        self.assertNotIn("geosphere_precip_snow_provider_probe.py", self.core_ci)
        self.assertNotIn("geosphere_precip_snow_live_smoke.mjs", self.core_ci)
        self.assertIn("GeoSphere availability", self.doc)

    def test_probe_requires_rr_rrm_sh_through_production_adapter(self) -> None:
        self.assertIn('"liquid_precipitation_depth_mm"', self.probe)
        self.assertIn('"precipitation_duration_min"', self.probe)
        self.assertIn('"snow_depth_cm"', self.probe)
        self.assertIn("fetch_metadata", self.probe)
        self.assertIn("fetch_station_dataset", self.probe)
        self.assertIn("prepare_historical_analysis_frame", self.probe)
        self.assertIn("annual_precipitation_indices", self.probe)
        self.assertIn("snow_season_indices", self.probe)
        self.assertIn("PREFERRED_STATION_NAMES", self.probe)
        self.assertIn("MAX_TOTAL_INTERVAL_ATTEMPTS", self.probe)

    def test_probe_uses_bounded_winter_windows_not_current_default_period(self) -> None:
        self.assertIn("def _winter_intervals", self.probe)
        self.assertIn("WINTER_WINDOW_DAYS", self.probe)
        self.assertIn("WINTER_YEARS_BACK", self.probe)
        self.assertIn("historical winter", self.doc)
        self.assertIn('"hourly_snow_available"', self.probe)
        self.assertIn("HOURLY_REQUIRED_CANONICAL", self.probe)
        self.assertNotIn('PREFERRED_STATION_IDS = ("11240",)', self.probe)

    def test_browser_smoke_supports_streamlit_segmented_date_fields(self) -> None:
        self.assertIn("async function dateControl", self.browser)
        self.assertIn('[role="group"]', self.browser)
        self.assertIn("await import('./pr83_precip_snow_live_smoke.mjs')", self.entry)
        self.assertIn("getByRole('spinbutton'", self.native)
        self.assertIn("[role=\"spinbutton\"]", self.browser)
        self.assertIn("async function setSegmentedDate", self.browser)
        self.assertIn("aria-valuenow", self.browser)
        self.assertIn("segment.fill(String(desired[part])", self.browser)
        self.assertIn("for (const part of ['year', 'month', 'day'])", self.browser)

    def test_browser_smoke_explicitly_selects_filtered_station(self) -> None:
        # R2.31: the explicit selection contract survives the removal of the
        # manual station list. Exercise the shared browser path, not old labels.
        helper = (ROOT / "deployment" / "r231_geosphere_browser.mjs").read_text(encoding="utf-8")
        self.assertIn("await openRequest(page,stationId,'klima-v2-10min','10 min')", self.browser)
        self.assertIn("await station(page,String(id))", self.native)
        self.assertIn("await selectUnifiedGeoSphere(page.mainFrame(),id)", self.native)
        self.assertIn("const expected='geosphere:'+stationId", self.browser)
        self.assertIn("fixture.station_name", self.browser)
        self.assertIn("assert.equal(activation.binding.collection,collection)", self.native)
        self.assertIn("await selectStationByName(page, frame, fixture.station_name, stationId)", self.browser)
        self.assertIn("await chooseNative(frame,'_r233_measured_countries','AUT')", self.browser)
        self.assertIn("await chooseNative(frame,'_r233_measured_datasets','GeoSphere Austria')", self.browser)
        self.assertIn("data-namespace=\"geosphere\"", helper)
        self.assertIn("data-kind=\"station\"", helper)
        self.assertIn("data-provider-id=", helper)
        self.assertIn("data-exact=\"true\"", helper)
        self.assertIn("await input.fill(id,", helper)
        self.assertIn("await option.click(", helper)
        self.assertIn("_r231_geosphere_station_receipt", helper)
        self.assertIn("getByText('ID: '+id,{exact:true})", helper)
        self.assertIn("_r231_geosphere_station_name", helper)
        self.assertIn("getByText(String(stationName),{exact:true})", helper)
        self.assertLess(helper.index("await option.click("), helper.index("_r231_geosphere_station_receipt"))
        self.assertLess(helper.index("_r231_geosphere_station_receipt"), helper.index("_r231_geosphere_station_name"))
        for retired in ("Search-result stations", "Use station from list", "Manual station selection"):
            self.assertNotIn(retired, self.browser)
            self.assertNotIn(retired, helper)
        self.assertNotIn("await waitForText(appFrame, `ID ${fixture.station_id}`);", self.browser)

    def test_browser_smoke_drives_exact_fixture_dates(self) -> None:
        self.assertIn("async function setDateInput", self.browser)
        self.assertIn("From date (UTC)", self.browser)
        self.assertIn("Through date (UTC)", self.browser)
        self.assertIn("fixture.ui_start_date", self.browser)
        self.assertIn("fixture.ui_end_date", self.browser)
        self.assertIn("rendered_start", self.browser)
        self.assertIn("rendered_end", self.browser)
        self.assertIn("x.from===start&&x.through===end", self.native)
        self.assertIn("activation.binding.request_start_utc", self.native)
        self.assertIn("activation.binding.request_end_exclusive_utc", self.native)
        self.assertIn("verifyMonthlyRequestReferences(activation.source_reference", self.native)

    def test_browser_smoke_uses_current_precipitation_navigation_label(self) -> None:
        self.assertIn("Climate — Precipitation & snow", self.browser)
        self.assertNotIn("waitForFrameContaining(page, 'Precipitation and Snow'", self.browser)
        self.assertNotIn("clickChoice(appFrame, 'Precipitation and Snow'", self.browser)

    def test_browser_smoke_exercises_new_0_7_analysis_families(self) -> None:
        expected = (
            "Annual precipitation indices",
            "Measured precipitation duration",
            "Precipitation-record occurrence",
            "Snow-cover duration",
            "Snow-season indices",
            "valid source-duration records",
            "recorded source intervals reach",
            "Native snow observations use 10-minute intervals",
            "July–June analysis year",
        )
        for text in expected:
            self.assertIn(text, self.browser)
        self.assertIn("Load measured climate data", self.browser)
        self.assertIn("fixture.native_valid_records[column]", self.browser)
        self.assertIn("await chartProof(page,title)", self.browser)
        self.assertIn("Source record count differs from independent provider probe", self.browser)
        self.assertIn("provider-fixture.json", self.workflow)
        self.assertIn("retention-days: 14", self.workflow)

    def test_hourly_snow_explorer_is_conditional_but_native_snow_routes_are_required(self) -> None:
        self.assertIn("if (fixture.hourly_snow_available) expectedOptions.push('Snow depth explorer')", self.browser)
        self.assertIn("Snow-cover duration", self.browser)
        self.assertIn("Snow-season indices", self.browser)
        self.assertIn("Hourly snow explorer admitted without strict-complete hourly snow", self.browser)
        self.assertIn("strict-complete hourly `sh`", self.doc)

    def test_smoke_does_not_freeze_provider_measurements(self) -> None:
        self.assertNotIn("expected_precipitation_mm", self.probe)
        self.assertNotIn("expected_snow_depth_cm", self.probe)
        self.assertIn("No measured provider values are committed as golden data", self.doc)


if __name__ == "__main__":
    unittest.main()
