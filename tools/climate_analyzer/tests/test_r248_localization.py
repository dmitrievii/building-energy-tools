"""R2.48 regression: locale authority, physical record semantics and layout."""
import unittest
import pandas as pd
import plotly.graph_objects as go
from epw_climate_analyzer.i18n import SUPPORTED_LOCALES,tr
from epw_climate_analyzer.i18n.explorer import ATMOSPHERIC_COLUMNS,explorer_locale
from epw_climate_analyzer.i18n.scientific import quantity_label,admitted_locale,source_statistics
from epw_climate_analyzer.p66_catalogue import LABELS
from epw_climate_analyzer.chart_presentation import ChartPresentationSettings,CANVAS_CUSTOM,apply_chart_presentation,responsive_external_labels


class R248LocalizationTests(unittest.TestCase):
    def test_registered_quantities_in_all_languages(self):
        for locale in SUPPORTED_LOCALES:
            self.assertEqual(explorer_locale({"_ige_i18n_locale":locale}),locale)
            for column in set(LABELS)|set(ATMOSPHERIC_COLUMNS):
                with self.subTest(locale=locale,column=column):
                    self.assertNotEqual(quantity_label(column,locale),column)
                    frame=pd.DataFrame({column:[1.,2.,3.]},index=pd.date_range("2020-01-01",periods=3,freq="MS"))
                    frame.attrs["canonical_native_resolution"]="monthly"
                    self.assertEqual(admitted_locale(frame,column,"Heat map",locale),locale)
                    text=source_statistics(frame,column,locale)
                    self.assertIn(quantity_label(column,locale),text)
                    if "direction" not in column:
                        self.assertIn(tr("finding.source.monthly_scope",locale=locale),text)

    def test_circular_monthly_records_never_infer_arithmetic_mean(self):
        frame=pd.DataFrame({"wind_direction_deg":[350.,10.]},index=pd.date_range("2020-01-01",periods=2,freq="MS"))
        frame.attrs["canonical_native_resolution"]="monthly"
        text=source_statistics(frame,"wind_direction_deg","de")
        self.assertIn("Herkunftsrichtungen",text)
        self.assertNotIn("180,0",text)

    def test_external_legend_uses_shared_spacing_and_keeps_coordinates(self):
        for width in (360,768,1280):
            for font in (12,18,26):
                fig=go.Figure([go.Scatter(x=[0,1],y=[1,2],name=n) for n in ("Außenlufttemperatur","Bodentemperatur","Taupunkttemperatur")])
                fig.update_layout(title="Zeitreihen und Überlagerung",xaxis_title="Zeit",legend={"orientation":"h","y":1.02,"yanchor":"bottom"})
                before=[(tuple(t.x),tuple(t.y),t.name) for t in fig.data]
                apply_chart_presentation(fig,ChartPresentationSettings(canvas=CANVAS_CUSTOM,custom_width=width,custom_height=640,font_size=font))
                self.assertEqual(fig.layout.legend.yref,"container")
                self.assertEqual(fig.layout.legend.yanchor,"bottom")
                self.assertGreater(fig.layout.margin.b,0)
                self.assertEqual(before,[(tuple(t.x),tuple(t.y),t.name) for t in fig.data])
                self.assertEqual(fig.layout.title.text,"Zeitreihen und Überlagerung")

    def test_wrapped_publication_restores_source_figure(self):
        fig=go.Figure([go.Scatter(x=[0,1],y=[1,2],name="Temperatura del suelo a 0,20 m de profundidad")])
        fig.update_layout(title="Superposición de series cronológicas",xaxis_title="Mes",legend={"orientation":"h","y":-.15})
        settings=ChartPresentationSettings(font_size=26)
        apply_chart_presentation(fig,settings)
        before=fig.to_plotly_json()
        with responsive_external_labels(fig,settings):
            self.assertIn("<br>",fig.data[0].name)
            self.assertEqual(fig.layout.legend.yanchor,"top")
            self.assertEqual(fig.layout.legend.yref,"container")
            self.assertGreater(fig.layout.margin.b,0)
            self.assertEqual(tuple(fig.data[0].y),(1,2))
        self.assertEqual(fig.to_plotly_json(),before)

    def test_internal_legend_is_not_relocated(self):
        fig=go.Figure(go.Scatter(x=[0,1],y=[1,2]))
        fig.update_layout(title="Test",xaxis_title="Time",legend={"orientation":"h","y":.8})
        apply_chart_presentation(fig,ChartPresentationSettings())
        self.assertEqual(fig.layout.legend.y,.8)




class R248HF9Tests(unittest.TestCase):
    def test_epw_header_month_alignment_and_exact_off_grid_depth(self):
        import numpy as np
        from epw_climate_analyzer.epw_header import EpwGroundTemperatureProfile
        from epw_climate_analyzer.ground_temperature import (
            AnnualHarmonic, MONTH_LABELS, monthly_ground_profile, epw_header_model_comparison,
        )
        harmonic = AnnualHarmonic(10., 4., 7., 8.062257748)
        for depth in (0., .37, .5, 2., 4.123):
            header = EpwGroundTemperatureProfile(depth, 2., 2000., 1000., (None,) + (8.,)*11)
            table = epw_header_model_comparison(harmonic, [header])
            expected = monthly_ground_profile(harmonic, np.array([depth]))
            self.assertEqual(list(table.month), list(range(1,13)))
            self.assertEqual(list(table.depth_m), [depth]*12)
            np.testing.assert_array_equal(table.periodic_model_c, expected.loc[depth, MONTH_LABELS])
            self.assertTrue(pd.isna(table.difference_k.iloc[0]))
            np.testing.assert_array_equal(table.difference_k.iloc[1:], table.periodic_model_c.iloc[1:]-8.)
        self.assertTrue(epw_header_model_comparison(harmonic, []).empty)

    def test_all_ranking_labels_and_chronology_are_localized(self):
        from epw_climate_analyzer.i18n.overview import label, table_display, extreme_date_display
        table=pd.DataFrame({"timestamp":["2026-07-28"],"max_humidity_ratio_g_kg":[17.77]})
        for locale in SUPPORTED_LOCALES:
            for index in range(120,127):
                text=tr(f"overview.label_{index}",locale=locale)
                self.assertTrue(text)
            self.assertEqual(label("Most humid days",locale),tr("overview.label_123",locale=locale))
            shown=table_display(table,locale,kind="extremes")
            date=label("Date",locale)
            self.assertIn(date,shown)
            self.assertNotIn("2026",extreme_date_display(shown,locale,"Graz TMYx 2007-2021.epw")[date].iloc[0])
            self.assertIn("2026",extreme_date_display(shown,locale,"Measured 2026")[date].iloc[0])
            self.assertEqual(table.iloc[0,0],"2026-07-28")

    def test_summary_display_does_not_change_csv_data(self):
        from epw_climate_analyzer.i18n.overview import table_display,formatted_summary_display,label,season_grouping_text
        summary=pd.DataFrame({"Season":["Winter"],"Hours":[2160],"Mean wind speed [m/s]":[2.]})
        frame=pd.DataFrame({"season":["Winter","Winter"],"month_index":[1,12]})
        for locale in SUPPORTED_LOCALES:
            shown=table_display(summary,locale,kind="summary")
            visible=formatted_summary_display(shown,summary,locale)
            self.assertEqual(visible.iloc[0,1], {"en":"2,160","de":"2.160","es":"2.160","ru":"2\u202f160"}[locale])
            self.assertEqual(shown.iloc[0,1],2160)
            self.assertTrue(season_grouping_text(frame,locale))

class R248HF10Tests(unittest.TestCase):
    def test_single_year_seasonal_amplitude_combines_winter(self):
        from epw_climate_analyzer.extended_visualization import amplitude_figure
        dates=pd.to_datetime(["2026-01-01","2026-02-01","2026-03-01","2026-04-01","2026-06-01","2026-07-01","2026-09-01","2026-10-01","2026-12-01"])
        frame=pd.DataFrame({"dry_bulb_temperature_c":[-5,0,1,2,3,5,6,9,8]},index=dates)
        fig=amplitude_figure(frame,"dry_bulb_temperature_c","Seasonal","Temperature")
        self.assertEqual(list(fig.data[0].x),["Winter","Spring","Summer","Autumn"])
        self.assertEqual(list(fig.data[0].y),[13,1,2,3])

    def test_night_threshold_eligible_hours(self):
        from epw_climate_analyzer.residual_findings import temperature_threshold_figure
        frame=pd.DataFrame({"dry_bulb_temperature_c":[21.]*24},index=pd.date_range("2026-01-01",periods=24,freq="h"))
        fig,note=temperature_threshold_figure(frame,"Daily",mode="Nighttime hours > 20 °C (20:00–06:59)")
        self.assertEqual(sum(fig.data[0].y),11)
        self.assertIn("11.0 valid eligible hours",note)
        self.assertNotIn("24.0 valid eligible hours",note)

    def test_day_ticks_keep_endpoint_without_collision(self):
        from epw_climate_analyzer.calendar_heatmap_axes import _day_positions
        ticks=_day_positions(list(range(1,366)))
        self.assertEqual((ticks[0],ticks[-1]),(1,365))
        self.assertNotIn(350,ticks)

if __name__=="__main__":
    unittest.main()
