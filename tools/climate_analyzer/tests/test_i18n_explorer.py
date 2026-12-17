"""R2.23 D2A: display-only explorer/calendar contracts."""
import json
import unittest
import plotly.graph_objects as go
import plotly.io as pio
from epw_climate_analyzer.i18n.explorer import (
    label, calendar_label, mark_explorer, apply_explorer_display, explorer_locale,
)
from epw_climate_analyzer.chart_overrides import chart_identity
from epw_climate_analyzer.p6_report import snapshot
from epw_climate_analyzer.figure_interpretation_contract import validate_snapshot_content

class ExplorerTests(unittest.TestCase):
    def test_calendar_labels(self):
        self.assertEqual(calendar_label("01<br>Mar", "de"), "01<br>Mär")
        self.assertEqual(calendar_label("Oct 2024", "ru"), "окт 2024")
        self.assertEqual(calendar_label("Winter", "es"), "Invierno")
        self.assertEqual(calendar_label("29.02", "es"), "29.02")
        self.assertEqual(calendar_label("Jan", "en"), "Jan")
        self.assertEqual(calendar_label("Jan user note", "de"), "Jan user note")

    def test_canonical_options(self):
        self.assertEqual(label("Time series / Profile","en"),"Time series / Profile")
        self.assertEqual(label("Native","en"),"Native observations")
        self.assertEqual(label("Monthly","ru"),"Месячный")
        self.assertEqual(explorer_locale({"climate_analyzer_navigation":"Wind and Ventilation","_ige_i18n_locale":"ru"}),"ru")
        for locale in ("en","de","es","ru"):
            self.assertEqual(explorer_locale({"climate_analyzer_navigation":"Sky and Daylight","_ige_i18n_locale":locale}),locale)
            self.assertEqual(explorer_locale({"climate_analyzer_navigation":"Precipitation and Snow","_ige_i18n_locale":locale}),locale)
            self.assertEqual(explorer_locale({"climate_analyzer_navigation":"Unimplemented page","_ige_i18n_locale":locale}),locale)
        self.assertNotEqual(label("Total sky cover","ru"),label("Total sky cover","en"))

    def test_chart_coordinates_and_snapshot(self):
        fig=go.Figure(go.Scatter(x=["Jan","Feb","Mar"],y=[-1.,2.,3.],name="Mean"))
        fig.update_layout(title="Temperature: Dry-bulb temperature · Monthly · Mean",
                          xaxis_title="Month",yaxis_title="°C")
        fig.update_xaxes(tickmode="array",tickvals=["Jan","Feb","Mar"],ticktext=["Jan","Feb","Mar"])
        original=json.loads(pio.to_json(fig))
        ident=chart_identity(fig,{})
        for lang in ("en","de","es","ru"):
            f=pio.from_json(pio.to_json(fig))
            mark_explorer(f,locale=lang,quantity="Dry-bulb temperature",chart_type="Time series / Profile",period="Monthly",representation="Mean")
            self.assertEqual(chart_identity(f,{}),ident)
            apply_explorer_display(f)
            raw=json.loads(pio.to_json(f))
            for key in ("x","y"):
                self.assertEqual(raw["data"][0][key],original["data"][0][key])
            self.assertEqual(raw["layout"]["xaxis"]["tickvals"],original["layout"]["xaxis"]["tickvals"])
            self.assertEqual(raw["layout"]["yaxis"],original["layout"]["yaxis"])
            if lang=="en":self.assertEqual(raw,original)
            else:
                self.assertNotEqual(raw["layout"]["title"],original["layout"]["title"])
                self.assertEqual(raw["layout"]["meta"]["ige_i18n_interpretation_locale"],"en")
            saved=snapshot(f,{"page":"Temperature"},"Canonical scientific interpretation.")
            self.assertTrue(validate_snapshot_content(saved))

    def test_heatmap_cells_and_user_overrides(self):
        fig=go.Figure(go.Heatmap(x=[1,2],y=[0,1],z=[[1.,2.],[3.,4.]]))
        fig.update_layout(title="Canonical",xaxis_title="Month",yaxis_title="Hour of day",
            meta={"r220_chart_overrides":{"title":"My title","axes":{"xaxis":{"title":"My axis"}}}})
        mark_explorer(fig,locale="ru",quantity="Dry-bulb temperature",chart_type="Heat map",
                      period="Month",comparison="Hour of day",statistic="Mean")
        fig.update_layout(title="My title",xaxis_title="My axis")
        apply_explorer_display(fig)
        self.assertEqual(fig.layout.title.text,"My title")
        self.assertEqual(fig.layout.xaxis.title.text,"My axis")
        self.assertEqual(tuple(tuple(row) for row in fig.data[0].z),((1.,2.),(3.,4.)))
        self.assertEqual(tuple(fig.data[0].x),(1,2))
        self.assertEqual(tuple(fig.data[0].y),(0,1))

if __name__=="__main__":
    unittest.main()
