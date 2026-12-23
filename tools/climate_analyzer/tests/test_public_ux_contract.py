from __future__ import annotations

import unittest
from pathlib import Path

from epw_climate_analyzer.ui_contract import (
    APP_BROWSER_TITLE,
    APP_NAME,
    APP_TAGLINE,
    NAVIGATION_KEY,
    NAVIGATION_LABELS,
    NAVIGATION_PAGES,
    PENDING_NAVIGATION_KEY,
    RESET_NAVIGATION_KEY,
    apply_queued_navigation,
    navigation_label,
    queue_navigation,
    queue_navigation_reset,
)


TOOL_ROOT = Path(__file__).resolve().parents[1]


class PublicUxContractTests(unittest.TestCase):
    def test_public_product_identity(self) -> None:
        self.assertEqual(APP_NAME, "Climate Analyzer")
        self.assertEqual(APP_BROWSER_TITLE, "Climate Analyzer | Building Energy Tools")
        self.assertIn("building design", APP_TAGLINE.lower())

    def test_navigation_contract_is_complete_and_unique(self) -> None:
        self.assertEqual(len(NAVIGATION_PAGES), 18)
        self.assertIn("Climate Anomalies", NAVIGATION_PAGES)
        self.assertEqual(navigation_label("Report"),"Report — Climate assessment")
        self.assertEqual(navigation_label("Outdoor Thermal Comfort"),"Design — Outdoor thermal comfort")
        self.assertEqual(navigation_label("Shading analysis"),"Design — Shading analysis")
        self.assertEqual(len(set(NAVIGATION_PAGES)), len(NAVIGATION_PAGES))
        self.assertEqual(set(NAVIGATION_LABELS), set(NAVIGATION_PAGES))
        labels = [navigation_label(page) for page in NAVIGATION_PAGES]
        self.assertEqual(len(set(labels)), len(labels))
        self.assertNotIn("Ground Temperature", NAVIGATION_PAGES)
        self.assertIn("Temperature", NAVIGATION_PAGES)
        self.assertIn("Time Series and Overlay", NAVIGATION_PAGES)
        self.assertEqual(
            navigation_label("Time Series and Overlay"),
            "Explore — Time series & overlay",
        )

    def test_navigation_exposes_expected_groups(self) -> None:
        labels = [navigation_label(page) for page in NAVIGATION_PAGES]
        self.assertEqual(labels[0], "Start — Climate source")
        for prefix in ("Climate —", "Explore —", "Design —", "Compare —", "Data —"):
            self.assertTrue(any(label.startswith(prefix) for label in labels), prefix)

    def test_navigation_is_queued_before_widget_state_is_changed(self) -> None:
        state: dict[str, object] = {NAVIGATION_KEY: "Climate File Source"}
        queue_navigation(state, "Overview")
        self.assertEqual(state[NAVIGATION_KEY], "Climate File Source")
        self.assertEqual(state[PENDING_NAVIGATION_KEY], "Overview")
        apply_queued_navigation(state)
        self.assertEqual(state[NAVIGATION_KEY], "Overview")
        self.assertNotIn(PENDING_NAVIGATION_KEY, state)

    def test_navigation_reset_is_applied_on_next_render(self) -> None:
        state: dict[str, object] = {NAVIGATION_KEY: "Climate File Source"}
        queue_navigation_reset(state)
        self.assertEqual(state[NAVIGATION_KEY], "Climate File Source")
        self.assertTrue(state[RESET_NAVIGATION_KEY])
        apply_queued_navigation(state)
        self.assertNotIn(NAVIGATION_KEY, state)
        self.assertNotIn(RESET_NAVIGATION_KEY, state)

    def test_unknown_navigation_target_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            queue_navigation({}, "Unknown page")

    def test_climate_source_map_is_lazy_rendered(self) -> None:
        source = (TOOL_ROOT / "app.py").read_text(encoding="utf-8")
        self.assertNotIn('st.tabs(["Upload EPW", "Find climate"])', source)
        self.assertIn('source_mode = localized_radio(st,state,', source)
        self.assertIn('key="climate_source_mode"', source)
        self.assertIn('if source_mode == "Upload EPW":', source)
        upload_branch = source.split('if source_mode == "Upload EPW":', 1)[1].split('if source_mode == "GeoSphere Austria":', 1)[0]
        self.assertIn("return", upload_branch)

    def test_essential_landing_copy_does_not_use_low_contrast_caption(self) -> None:
        source = (TOOL_ROOT / "app.py").read_text(encoding="utf-8")
        self.assertNotIn("st.caption(APP_RELEASE_LABEL)", source)
        self.assertNotIn("st.write(APP_RELEASE_LABEL)", source)
        service = (TOOL_ROOT / "epw_climate_analyzer" / "sidebar_layout.py").read_text(encoding="utf-8")
        self.assertNotIn('st.markdown(tr("about.content", locale=locale))', source)
        self.assertIn('st.markdown(tr("about.content", locale=locale))', service)
        from epw_climate_analyzer.about_content import ABOUT_MARKDOWN
        from localized_legacy_contract import assert_catalog_label
        assert_catalog_label(self, service, "about.content", ABOUT_MARKDOWN)
        self.assertNotIn(
            'st.caption(\n        "Start with an EPW weather file from your computer or select a climate from the reviewed "',
            source,
        )


    def test_sidebar_navigation_and_settings_share_flat_left_alignment(self) -> None:
        from epw_climate_analyzer.sidebar_layout import NAV_CSS

        self.assertIn("justify-content:flex-start!important", NAV_CSS)
        self.assertIn("text-align:left!important", NAV_CSS)
        self.assertIn('button [data-testid="stMarkdownContainer"]', NAV_CSS)
        self.assertIn('[data-testid="stExpander"] summary', NAV_CSS)
        self.assertIn('[data-testid="stExpander"] details', NAV_CSS)
        self.assertIn("border:0!important", NAV_CSS)
        self.assertIn("summary:focus-visible", NAV_CSS)
        self.assertIn("button > div > span", NAV_CSS)
        self.assertIn('stSidebarUserContent', NAV_CSS)
        self.assertIn('padding-left:1.25rem!important', NAV_CSS)
        self.assertIn('min-height:2rem!important', NAV_CSS)

    def test_epw_filename_is_provenance_not_sidebar_copy(self) -> None:
        source = (TOOL_ROOT / "app.py").read_text(encoding="utf-8")
        self.assertNotIn("climate_area.caption(epw.name)", source)
        self.assertNotIn('st.write(f"Selected file: `{local_file.name}`")', source)
        self.assertIn('st.caption(ui_text(st.session_state,"fq14.source_file",name=epw.name))', source)
        from localized_legacy_contract import assert_catalog_label
        assert_catalog_label(self, source, "fq14.source_file", "Source file: {name}")
        self.assertIn("source=source_name or epw.name", source)


    def test_overview_uses_global_filter_without_secondary_scope(self) -> None:
        source = (TOOL_ROOT / "app.py").read_text(encoding="utf-8")
        overview = source.split("def render_overview(", 1)[1].split("def render_temperature(", 1)[0]
        self.assertNotIn("Statistics scope", overview)
        self.assertNotIn("Current sidebar filter", overview)
        self.assertIn("metric_cards(df)", overview)
        self.assertIn("render_calculated_epw_statistics(df,source_name=source_name or epw.name)", overview)
        self.assertIn("reference_df=full_df", overview)


    def test_calculated_humidity_ratio_reports_both_percentiles(self) -> None:
        import pandas as pd
        from epw_climate_analyzer.statistics import calculated_statistics_tables

        df = pd.DataFrame(
            {"humidity_ratio_g_kg": [1.0, 2.0, 3.0, 4.0, 5.0, float("nan")]},
            index=pd.date_range("2020-01-01", periods=6, freq="h"),
        )
        table = calculated_statistics_tables(df)["Humidity and psychrometrics"].set_index("Metric")
        self.assertEqual(table.loc["Humidity ratio P05 / P95", "Value"], "1.2 / 4.8")
        self.assertEqual(table.loc["Humidity ratio P05 / P95", "Unit"], "g/kg dry air")
        missing = calculated_statistics_tables(df.assign(humidity_ratio_g_kg=float("nan")))["Humidity and psychrometrics"].set_index("Metric")
        self.assertEqual(missing.loc["Humidity ratio P05 / P95", "Value"], "n/a / n/a")


    def test_calculated_wind_speed_reports_both_percentiles(self) -> None:
        import pandas as pd
        from epw_climate_analyzer.statistics import calculated_statistics_tables

        df = pd.DataFrame(
            {"wind_speed_m_s": [0.0, 1.0, 2.0, 3.0, 4.0, float("nan")]},
            index=pd.date_range("2020-01-01", periods=6, freq="h"),
        )
        table = calculated_statistics_tables(df)["Wind"].set_index("Metric")
        self.assertEqual(table.loc["Wind speed P05 / P95", "Value"], "0.2 / 3.8")
        self.assertEqual(table.loc["Wind speed P05 / P95", "Unit"], "m/s")
        missing = calculated_statistics_tables(df.assign(wind_speed_m_s=float("nan")))["Wind"].set_index("Metric")
        self.assertEqual(missing.loc["Wind speed P05 / P95", "Value"], "n/a / n/a")


    def test_compare_summary_renders_only_selected_ranking(self) -> None:
        source = (TOOL_ROOT / "app.py").read_text(encoding="utf-8")
        summary = source.split("def render_compare_summary(", 1)[1].split("def render_compare_temperature(", 1)[0]
        self.assertNotIn("hdd_cdd_grouped_chart(", summary)
        self.assertEqual(summary.count("render_plot("), 1)
        self.assertIn("ranking_result(metrics,metric,reference_name,coverage=coverage,locale=locale)", summary)
        self.assertIn("render_plot(fig,note)", summary)

    def test_ranked_interpretation_uses_selected_quantity(self) -> None:
        import pandas as pd
        from epw_climate_analyzer.comparison import ranked_metric_interpretation

        metric = "Mean wind speed [m/s]"
        frame = pd.DataFrame({
            "Climate": ["A", "B", "C"],
            metric: [1.0, 3.5, float("nan")],
            "HDD18 [K·h]": [3000, 1000, 2000],
        })
        result = ranked_metric_interpretation(frame, metric, "A")
        self.assertIn("1 m/s in A", result)
        self.assertIn("3.5 m/s in B", result)
        self.assertIn("+2.5 m/s", result)
        self.assertNotIn("HDD", result)
        self.assertNotIn("K·h", result)
        self.assertIn("No valid values", ranked_metric_interpretation(frame.assign(**{metric: float("nan")}), metric))


    def test_comparison_wind_rose_title_band_and_compass(self) -> None:
        from types import SimpleNamespace
        import pandas as pd
        from epw_climate_analyzer.comparison import wind_rose_small_multiples

        data = pd.DataFrame({"wind_direction_deg": [0., 90., 180., 270.],
                             "wind_speed_m_s": [1., 3., 5., 7.]})
        climates = [SimpleNamespace(display_name=name, data=data) for name in
                    ("AUT_ST_Graz.AP.112400_TMYx.2004-2018.epw", "Dubai.Intl.AP — ARE", "Third climate")]
        fig = wind_rose_small_multiples(climates)
        self.assertEqual(len(fig.layout.annotations), 3)
        for i, annotation in enumerate(fig.layout.annotations):
            polar = fig.get_subplot(i // 2 + 1, i % 2 + 1)
            self.assertGreater(annotation.y, polar.domain.y[1])
            self.assertEqual(annotation.yanchor, "top")
            self.assertEqual(polar.angularaxis.rotation, 90)
            self.assertEqual(polar.angularaxis.direction, "clockwise")
            self.assertEqual(polar.angularaxis.ticktext[0], "N")
        self.assertIn("<br>", fig.layout.annotations[0].text)


    def test_comparison_management_and_analysis_are_lazy_routes(self) -> None:
        source = (TOOL_ROOT / "app.py").read_text(encoding="utf-8")
        route = source.split("def render_r223_epw_comparison(", 1)[1].split("def render_calculated_epw_statistics(", 1)[0]
        self.assertIn('"Manage climates"', route)
        self.assertIn('on_change="rerun"', route)
        self.assertIn('key="comparison_active_tab_"+locale', route)
        self.assertIn('if tabs[0].open:', route)
        self.assertIn('with tabs[0]:', route)
        self.assertIn('if manager is None:render_r223_epw_comparison_basket(active_file)', route)
        self.assertIn('else:manager()', route)
        self.assertIn('if tab.open', route)
        self.assertIn('with tabs[active_index]:', route)
        self.assertLess(route.index('render_r223_epw_comparison_basket(active_file)'), route.index('load_comparison_datasets('))
        self.assertIn('state.get("_comparison_active_view","Manage climates" if len(payloads)<2 else "Summary")', route)

        # Execute the actual application route, not a second implementation
        # of its control flow. Both management paths must return without EPW
        # analysis even with two retained payloads. Mixed summary dispatch
        # must never enter the legacy EPW parser or management callback.
        import ast
        from unittest.mock import MagicMock, Mock, patch
        from epw_climate_analyzer import universal_comparison as unified
        fn = next(n for n in ast.parse(source).body
                  if isinstance(n, ast.FunctionDef) and n.name == "render_r223_epw_comparison")
        ui = MagicMock()
        ui.session_state = {}
        basket = Mock()
        load = Mock(side_effect=AssertionError("EPW analysis invoked on wrong route"))
        ns = {"st": ui, "get_comparison_payloads": lambda: [{}, {}],
              "render_r223_epw_comparison_basket": basket, "load_comparison_datasets": load}
        exec("from __future__ import annotations\n" + ast.get_source_segment(source, fn), ns)
        render = ns["render_r223_epw_comparison"]
        active = object()
        manager = Mock()
        tabs = [MagicMock() for _ in range(10)]
        for i, tab in enumerate(tabs):tab.open = i == 0
        ui.tabs.return_value = tabs
        render(active, "pressure", None, 101325.)
        basket.assert_called_once_with(active)
        load.assert_not_called()
        basket.reset_mock()
        render(active, "pressure", None, 101325., manager=manager, measured_records={"A": object()})
        manager.assert_called_once_with()
        basket.assert_not_called()
        load.assert_not_called()
        # The mixed analysis is a separate lazy route; the selected tab
        # must invoke only the universal renderer.
        manager.reset_mock()
        tabs[0].open = False
        tabs[1].open = True
        ui.tabs.return_value = tabs[:2]
        records = {"A": object()}
        with patch.object(unified, "render_analysis") as analysis:
            render(active, "pressure", None, 101325., manager=manager, measured_records=records)
            analysis.assert_called_once_with(ui, [{}, {}], records)
        manager.assert_not_called()
        basket.assert_not_called()
        load.assert_not_called()

    def test_comparison_shared_preferences_survive_hidden_management_controls(self) -> None:
        source = (TOOL_ROOT / "app.py").read_text(encoding="utf-8")
        controls = source.split("def comparison_controls(", 1)[1].split("def get_reference_and_target(", 1)[0]
        self.assertIn('state.get("_comparison_control_preferences", {})', controls)
        self.assertIn('state["_comparison_control_preferences"] = {', controls)
        self.assertIn('value=tuple(saved.get("hour_range", (0, 23)))', controls)
        self.assertIn('if reference not in climate_names:', controls)


    def test_quarter_pixel_heatmap_contour_defaults_and_rendering(self) -> None:
        import plotly.graph_objects as go
        from epw_climate_analyzer.heatmap_controls import DEFAULT, get_preferences, STORE
        from epw_climate_analyzer.heatmap_presentation import (
            CONTOURS, HYBRID, CONTOUR_MIN_WIDTH, apply_heatmap_presentation,
            context_from_state,
        )
        from epw_climate_analyzer.chart_presentation import ChartPresentationSettings, EXTRA_DEFAULTS

        self.assertEqual(CONTOUR_MIN_WIDTH, 0.25)
        self.assertEqual(DEFAULT["width"], 0.25)
        self.assertEqual(context_from_state({})["width"], 0.25)
        self.assertEqual(ChartPresentationSettings().contour_width, 0.25)
        self.assertEqual(EXTRA_DEFAULTS["contour_width"], 0.25)
        self.assertEqual(get_preferences({STORE: {"existing": {"width": 1.5}}}, "existing")["width"], 1.5)
        for mode in (CONTOURS, HYBRID):
            fig = go.Figure(go.Heatmap(
                x=[0, 1, 2], y=[1, 2, 3], z=[[0, 5, 10], [5, 10, 15], [10, 15, 20]],
                colorbar={"title": "°C"},
            ))
            apply_heatmap_presentation(fig, mode)
            self.assertEqual(len(fig.data), 2)
            self.assertEqual(fig.data[-1].type, "contour")
            self.assertEqual(fig.data[-1].line.width, 0.25)
            apply_heatmap_presentation(fig, mode, width=0.1)
            self.assertEqual(fig.data[-1].line.width, 0.25)
            apply_heatmap_presentation(fig, mode, width=0.75)
            self.assertEqual(fig.data[-1].line.width, 0.75)
        controls = (TOOL_ROOT / "epw_climate_analyzer" / "heatmap_controls.py").read_text(encoding="utf-8")
        self.assertIn('min_value=CONTOUR_MIN_WIDTH', controls)
        self.assertIn('max_value=CONTOUR_MAX_WIDTH,step=.25', controls)


    def test_calendar_heatmap_interpretation_date_and_hour_intervals(self) -> None:
        import pandas as pd
        import plotly.graph_objects as go
        from epw_climate_analyzer.period_display import format_heatmap_cell, format_hour_interval
        from epw_climate_analyzer.temperature_findings import temperature_figure_interpretation

        single = pd.DataFrame({"dry_bulb_temperature_c": [0., 10.]},
                              index=pd.to_datetime(["2026-01-04 07:00", "2026-01-04 23:00"]))
        pooled = pd.concat([single, single.set_axis(single.index + pd.DateOffset(years=1))])

        def cell(x, y, period, comparison, frame):
            fig = go.Figure(go.Heatmap(x=[x], y=[y], z=[[1.]]))
            fig.update_layout(xaxis_title=period, yaxis_title=comparison)
            return format_heatmap_cell(fig, fig.data[0], (0, 0), frame)

        self.assertEqual(format_hour_interval(0), "00:00–01:00")
        self.assertEqual(format_hour_interval(23), "23:00–24:00")
        self.assertEqual(cell("2026-01-04", 7, "Day", "Hour of day", single),
                         "04.01.2026, 07:00–08:00")
        self.assertEqual(cell(4, 7, "Day", "Hour of day", single), "04.01.2026, 07:00–08:00")
        self.assertEqual(cell(4, 7, "Day", "Hour of day", pooled), "04.01, 07:00–08:00")
        self.assertEqual(cell(61, 7, "Day", "Hour of day", single), "01.03.2026, 07:00–08:00")
        self.assertEqual(cell(60, 2024, "Day", "Year", pooled), "29.02.2024")
        self.assertEqual(cell("2026-W01", 7, "Week", "Hour of day", single),
                         "Week 01, 2026, 07:00–08:00")
        self.assertEqual(cell(1, 2026, "Month", "Year", pooled), "January 2026")
        self.assertEqual(cell(1, 7, "Month", "Hour of day", pooled), "January, 07:00–08:00")
        fig = go.Figure(go.Heatmap(x=["2026-01-04"], y=[7, 23], z=[[0.], [10.]]))
        fig.update_layout(xaxis_title="Day", yaxis_title="Hour of day")
        note = temperature_figure_interpretation(single, fig, "heatmap")
        self.assertIn("04.01.2026, 07:00–08:00", note)
        self.assertIn("04.01.2026, 23:00–24:00", note)


if __name__ == "__main__":
    unittest.main()
