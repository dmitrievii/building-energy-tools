from __future__ import annotations

from pathlib import Path
import unittest

import pandas as pd

from epw_climate_analyzer.historical_capabilities import available_historical_pages
from epw_climate_analyzer.precipitation import occurrence_hours, occurrence_records, precipitation_summary

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "app.py"


class GeoSphere062PrecipitationSnowTests(unittest.TestCase):
    @staticmethod
    def frame(freq: str, periods: int = 6) -> pd.DataFrame:
        idx = pd.date_range("2026-01-01T00:00:00Z", periods=periods, freq=freq)
        frame = pd.DataFrame(
            {
                "liquid_precipitation_depth_mm": [0.2] * periods,
                "snow_depth_cm": [2.0] * periods,
                "season": ["Winter"] * periods,
            },
            index=idx,
        )
        return frame

    def test_snow_cover_duration_is_cadence_aware(self) -> None:
        ten = self.frame("10min")
        ten.attrs["canonical_native_interval_minutes"] = 10
        hourly = self.frame("1h")
        hourly.attrs["canonical_native_interval_minutes"] = 60
        self.assertAlmostEqual(float(occurrence_hours(ten, "snow_depth_cm", 0.0, "Daily", inclusive=False).iloc[0, 0]), 1.0)
        self.assertAlmostEqual(float(occurrence_hours(hourly, "snow_depth_cm", 0.0, "Daily", inclusive=False).iloc[0, 0]), 6.0)
        self.assertAlmostEqual(float(precipitation_summary(ten)["snow_cover_hours"]), 1.0)
        self.assertAlmostEqual(float(precipitation_summary(hourly)["snow_cover_hours"]), 6.0)

    def test_precipitation_occurrence_remains_record_count_not_duration(self) -> None:
        ten = self.frame("10min")
        ten.attrs["canonical_native_interval_minutes"] = 10
        counts = occurrence_records(ten, "liquid_precipitation_depth_mm", 0.1, "Daily")
        self.assertEqual(float(counts.iloc[0, 0]), 6.0)
        self.assertEqual(counts.columns.tolist(), ["records"])

    def test_missing_timestamp_gap_adds_no_snow_duration(self) -> None:
        idx = pd.to_datetime([
            "2026-01-01T00:00:00Z",
            "2026-01-01T00:10:00Z",
            "2026-01-01T01:00:00Z",
        ])
        frame = pd.DataFrame({"snow_depth_cm": [1.0, 1.0, 1.0], "season": ["Winter"] * 3}, index=idx)
        frame.attrs["canonical_native_interval_minutes"] = 10
        hours = occurrence_hours(frame, "snow_depth_cm", 0.0, "Daily", inclusive=False)
        self.assertAlmostEqual(float(hours.iloc[0, 0]), 0.5)

    def test_historical_precipitation_page_is_observation_gated(self) -> None:
        rr = pd.DataFrame({"liquid_precipitation_depth_mm": [0.0, 0.2]}, index=pd.date_range("2026-01-01", periods=2, freq="10min", tz="UTC"))
        sh = pd.DataFrame({"snow_depth_cm": [0.0, 1.0]}, index=rr.index)
        empty = pd.DataFrame({"liquid_precipitation_depth_mm": [pd.NA, pd.NA]}, index=rr.index)
        self.assertIn("Precipitation and Snow", available_historical_pages(rr))
        self.assertIn("Precipitation and Snow", available_historical_pages(sh))
        self.assertNotIn("Precipitation and Snow", available_historical_pages(empty))


class GeoSphere062UiContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.source = APP.read_text(encoding="utf-8")

    def test_variable_selection_is_one_editable_checkbox_table(self) -> None:
        self.assertIn('st.markdown(provider_text(st.session_state, "#### Measured variables to load"))', self.source)
        from localized_legacy_contract import assert_catalog_label
        assert_catalog_label(self, self.source, "provider.measured", "#### Measured variables to load", source_key="#### Measured variables to load")
        self.assertIn("edited_variables = st.data_editor(", self.source)
        self.assertIn('st.column_config.CheckboxColumn(provider_text(st.session_state, "Load")', self.source)
        from localized_legacy_contract import assert_catalog_label
        assert_catalog_label(self, self.source, "provider.load", "Load", source_key="Load")
        self.assertNotIn('key="geosphere_provider_parameters"', self.source)
        self.assertNotIn('with st.expander("Measured variables and provenance"', self.source)

    def test_geosphere_map_reuses_find_climate_persistent_map_engine(self) -> None:
        self.assertIn("GeoSphere uses the same persistent clustered Leaflet engine as Find climate", self.source)
        self.assertIn("station_catalog_persistent_map_layers(", self.source)
        self.assertIn("marker_payload=marker_payload", self.source)
        self.assertIn('returned_objects=["last_object_clicked_tooltip"]', self.source)
        import ast
        tree=ast.parse(self.source)
        route=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=="render_geosphere_source")
        body=ast.get_source_segment(self.source,route)
        self.assertIn('map_view_epoch_widget_key = f"geosphere_selectable_cluster_map_{map_view_epoch}"',body)
        self.assertIn('key=map_view_epoch_widget_key',body)
        self.assertIn('widget_key=map_view_epoch_widget_key, epoch_key="geosphere_map_view_epoch"',body)
        self.assertIn("on_change=lambda: commit_station_map_click(",body)
        self.assertIn('tiles="OpenStreetMap"', self.source)

    def test_precipitation_ui_keeps_source_occurrence_and_duration_semantically_separate(self) -> None:
        # 0.7 deliberately routes occurrence and thresholded snow-state duration
        # through the provider-native frame. Conserved totals/duration stay on
        # the canonical hourly analysis frame.
        self.assertIn("counts = occurrence_records(", self.source)
        self.assertIn('source_df,\n            "liquid_precipitation_depth_mm"', self.source)
        self.assertIn('y="records"', self.source)
        self.assertIn('snow_hours_panel(source_df,render_plot)', self.source)
        from epw_climate_analyzer.residual_findings import snow_hours_figure
        from epw_climate_analyzer.precipitation import occurrence_hours
        import pandas as pd
        df=pd.DataFrame({"snow_depth_cm":[0.,2.,float("nan"),4.]},index=pd.date_range("2026-01-01",periods=4,freq="10min"))
        df.attrs["canonical_native_interval_minutes"]=10
        fig,note=snow_hours_figure(df,"Daily")
        self.assertAlmostEqual(float(fig.data[0].y[0]),float(occurrence_hours(df,"snow_depth_cm",0.,"Daily",inclusive=False).iloc[0,0]))
        self.assertIn("Native snow observations use 10-minute intervals",note)
        self.assertIn("Precipitation-record occurrence", self.source)
        self.assertIn("Source records meeting threshold", self.source)
        self.assertIn("native cadence", self.source)
        self.assertIn("recorded source intervals reach", self.source)
        self.assertIn('elif page == "Precipitation and Snow":', self.source)
        self.assertNotIn("Precipitation-interval occurrence", self.source)
        self.assertNotIn("Analysis intervals meeting threshold", self.source)


if __name__ == "__main__":
    unittest.main()
