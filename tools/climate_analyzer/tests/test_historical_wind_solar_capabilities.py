from __future__ import annotations

import ast
import math
from pathlib import Path
import unittest

import pandas as pd

from epw_climate_analyzer.charts import wind_rose_chart
from epw_climate_analyzer.historical_capabilities import (
    available_historical_pages,
    has_numeric_observations,
    horizontal_irradiance_frame,
)


ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "app.py"


def sample_frame() -> pd.DataFrame:
    index = pd.date_range("2025-07-01T12:00:00Z", periods=6, freq="10min")
    df = pd.DataFrame(
        {
            "dry_bulb_temperature_c": [25.0] * 6,
            "relative_humidity_pct": [50.0] * 6,
            "wind_speed_m_s": [1.0, 2.0, 3.0, 4.0, 5.0, 6.0],
            "wind_direction_deg": [0.0, 45.0, 90.0, 135.0, 180.0, 225.0],
            "global_horizontal_radiation_wh_m2": [100.0] * 6,
            "diffuse_horizontal_radiation_wh_m2": [25.0] * 6,
            "month_index": [7] * 6,
            "hour_of_day": [12] * 6,
        },
        index=index,
    )
    df.attrs["canonical_native_interval_minutes"] = 10
    return df


class HistoricalCapabilityTests(unittest.TestCase):
    def test_pages_are_enabled_only_by_actual_numeric_observations(self) -> None:
        df = sample_frame()
        pages = available_historical_pages(df)
        self.assertIn("Solar and Radiation", pages)
        self.assertIn("Wind and Ventilation", pages)
        self.assertIn("Temperature", pages)
        self.assertIn("Humidity and Psychrometrics", pages)

        missing = df.copy()
        missing["wind_speed_m_s"] = float("nan")
        missing["wind_direction_deg"] = float("nan")
        missing["global_horizontal_radiation_wh_m2"] = float("nan")
        missing["diffuse_horizontal_radiation_wh_m2"] = float("nan")
        missing_pages = available_historical_pages(missing)
        self.assertNotIn("Solar and Radiation", missing_pages)
        self.assertNotIn("Wind and Ventilation", missing_pages)
        self.assertFalse(has_numeric_observations(missing, "wind_speed_m_s"))

    def test_horizontal_irradiance_uses_declared_native_interval(self) -> None:
        converted = horizontal_irradiance_frame(sample_frame())
        self.assertTrue((converted["global_horizontal_irradiance_w_m2"] == 600.0).all())
        self.assertTrue((converted["diffuse_horizontal_irradiance_w_m2"] == 150.0).all())
        self.assertEqual(converted.attrs["canonical_native_interval_minutes"], 10)

    def test_wind_rose_integrates_physical_hours(self) -> None:
        fig = wind_rose_chart(sample_frame(), "Historical wind rose")
        total_hours = sum(sum(float(v) for v in trace.r) for trace in fig.data if getattr(trace, "r", None) is not None)
        self.assertTrue(math.isclose(total_hours, 1.0, abs_tol=1e-9))

    def test_historical_ui_exposes_measured_wind_and_horizontal_solar_only(self) -> None:
        source = APP.read_text(encoding="utf-8")
        ast.parse(source)
        self.assertIn("def render_historical_wind", source)
        self.assertIn("canonical wind UI is source-neutral", source)
        self.assertIn('("Wind gust speed", "wind_gust_speed_m_s")', source)
        self.assertIn('("Wind gust direction", "wind_gust_direction_deg")', source)
        self.assertIn('st.selectbox(display("Wind dataset")', source)
        self.assertIn("def render_historical_solar", source)
        self.assertIn("available_historical_pages(dataset.data)", source)
        self.assertIn("Global horizontal irradiance", source)
        self.assertIn("DNI and plane-of-array", source)
        self.assertIn("routes remain intentionally unavailable", source)
        self.assertIn('elif page == "Solar and Radiation":', source)
        self.assertIn('elif page == "Wind and Ventilation":', source)

        solar_start = source.index("def render_historical_solar")
        solar_end = source.index("def render_canonical_climate_analysis", solar_start)
        solar_body = source[solar_start:solar_end]
        self.assertIn('st.header(heading("Solar and Radiation",get_locale(state)))', solar_body)
        self.assertIn('_select_domain_analysis("Solar and Radiation",options)', solar_body)
        self.assertNotIn("direct_normal_radiation", solar_body)
        self.assertNotIn("orientation_annual_radiation", solar_body)
        self.assertNotIn("sun_path_chart", solar_body)


    def test_historical_solar_actual_canonical_menu_and_horizontal_admission(self):
        from streamlit.testing.v1 import AppTest
        source = APP.read_text(encoding="utf-8")
        tree = ast.parse(source)
        definitions = {n.name: ast.get_source_segment(source, n)
                       for n in tree.body if isinstance(n, ast.FunctionDef)}
        script = """
import pandas as pd
import streamlit as st
def render_profile_controls(frame, column, unit, selected, *args, **kwargs):
    st.session_state["test_quantity"] = column
    st.session_state["test_unit"] = unit
    st.session_state["test_value"] = float(frame[column].iloc[0])
def render_plot(fig, text):
    pass
"""
        script += "\n" + ast.get_source_segment(
            Path(__file__).read_text(encoding="utf-8"),
            next(n for n in ast.parse(Path(__file__).read_text(encoding="utf-8")).body
                 if isinstance(n, ast.FunctionDef) and n.name == "sample_frame"))
        script += "\n" + "\n".join(definitions[n] for n in (
            "_select_domain_analysis", "render_historical_solar"))
        for setup, expected, column, value in (
            ("", ["Radiation variable explorer", "Monthly radiation", "Radiation totals",
                  "Cooling-risk solar hours", "Reference solar protection screening",
                  "Solar scatter relationships"], "global_horizontal_irradiance_w_m2", 600.0),
            ('df = df.drop(columns=["global_horizontal_radiation_wh_m2"])',
             ["Radiation variable explorer", "Monthly radiation", "Radiation totals"],
             "diffuse_horizontal_irradiance_w_m2", 150.0),
        ):
            with self.subTest(setup=setup):
                app = AppTest.from_string(script + "\ndf = sample_frame()\n" + setup
                                          + "\nrender_historical_solar(df)", default_timeout=45).run()
                self.assertFalse(app.exception)
                menu = app.selectbox(key="r223_solar_analysis")
                self.assertEqual(menu.label, "Analysis type")
                self.assertEqual(menu.options, expected)
                self.assertEqual(menu.value, "Radiation variable explorer")
                self.assertEqual(app.session_state["test_quantity"], column)
                self.assertEqual(app.session_state["test_unit"], "W/m²")
                self.assertAlmostEqual(app.session_state["test_value"], value)
                self.assertNotIn("Radiation by façade orientation", menu.options)
                self.assertNotIn("Orientation-tilt heatmap", menu.options)


if __name__ == "__main__":
    unittest.main()
