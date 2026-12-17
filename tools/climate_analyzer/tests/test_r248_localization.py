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


if __name__=="__main__":
    unittest.main()
