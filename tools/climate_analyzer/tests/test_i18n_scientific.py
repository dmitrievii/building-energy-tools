"""D2B: shared structured temperature interpretations and quantity-first dispatch."""
import unittest
import pandas as pd
import plotly.graph_objects as go
from epw_climate_analyzer.profile_interpretation import profile_interpretation,generic_figure_interpretation
from epw_climate_analyzer.i18n.scientific import admitted_locale, mark_narrative
from epw_climate_analyzer.i18n.explorer import mark_explorer,apply_explorer_display
from epw_climate_analyzer.p6_report import snapshot
from epw_climate_analyzer.figure_interpretation_contract import validate_snapshot_content

class ScientificLocaleTests(unittest.TestCase):
    def setUp(self):
        self.df=pd.DataFrame({"dry_bulb_temperature_c":[10.,20.,30.]*16,
                              "dew_point_temperature_c":[5.,12.,16.]*16,
                              "wet_bulb_temperature_c":[7.,15.,20.]*16},
                             index=pd.date_range("2024-01-01",periods=48,freq="h"))
        self.fig=go.Figure(go.Scatter(x=["Jan","Feb"],y=[10.,20.],name="Mean"))
        self.fig.update_layout(title="Temperature · Monthly · Mean")
    def test_dry_profile_same_values_and_snapshot(self):
        original=profile_interpretation(self.df,self.fig,"profile",domain="Temperature",column="dry_bulb_temperature_c")
        self.assertIn("10.0",original)
        for lang in ("de","es","ru"):
            fig=go.Figure(self.fig)
            note=profile_interpretation(self.df,fig,"profile",domain="Temperature",column="dry_bulb_temperature_c",locale=lang)
            self.assertIn("10,0",note)
            self.assertIn("20,0",note)
            self.assertNotEqual(note,original)
            mark_explorer(fig,locale=lang,quantity="Dry-bulb temperature",chart_type="Time series / Profile",period="Monthly",representation="Mean")
            mark_narrative(fig,lang)
            apply_explorer_display(fig)
            self.assertEqual(fig.layout.meta["ige_i18n_interpretation_locale"],lang)
            self.assertEqual(list(fig.data[0].y),[10.,20.])
            self.assertTrue(validate_snapshot_content(snapshot(fig,{"page":"Temperature"},note)))
    def test_quantity_first_moisture_profile(self):
        for col in ("dew_point_temperature_c","wet_bulb_temperature_c"):
            a=profile_interpretation(self.df,self.fig,"profile",domain="Temperature",column=col,locale="ru")
            b=profile_interpretation(self.df,self.fig,"profile",domain="Humidity and Psychrometrics",column=col,locale="ru")
            self.assertEqual(a,b)
            self.assertIn("10,0",a)
            self.assertIn("20,0",a)
    def test_explicit_scope_and_english_fallback(self):
        self.assertEqual(admitted_locale(self.df,"dry_bulb_temperature_c","Heat map","de",self.fig),"de")
        self.assertEqual(admitted_locale(self.df,"dew_point_temperature_c","Heat map","ru",self.fig),"ru")
        self.assertEqual(admitted_locale(self.df,"wet_bulb_temperature_c","Time series / Profile","es",self.fig),"es")
        self.assertEqual(admitted_locale(self.df,"dry_bulb_temperature_c","Ridgeline plot","ru",self.fig),"ru")
        fig=go.Figure(self.fig)
        fig.add_scatter(x=[1],y=[1],name="Quantiles")
        self.assertEqual(admitted_locale(self.df,"dry_bulb_temperature_c","Duration curve","de",fig),"de")
    def test_distribution_from_source_quantiles(self):
        for lang in ("de","es","ru"):
            text=generic_figure_interpretation(self.df,self.fig,"Histogram",domain="Temperature",column="dry_bulb_temperature_c",args=("all",),locale=lang)
            self.assertIn("10,0",text)
            self.assertIn("30,0",text)
            self.assertIn("20,0",text)
    def test_extended_interpretation(self):
        from epw_climate_analyzer.ridgeline import ridgeline_figure
        from epw_climate_analyzer.extended_visualization import diurnal_statistics,diurnal_figure,amplitude_figure
        col="dry_bulb_temperature_c"
        table=diurnal_statistics(self.df,col,[1])
        diurnal=diurnal_figure(table,col,"°C")
        amp=amplitude_figure(self.df,col,"Daily","Dry-bulb temperature")
        for route,fig,args in (("diurnal",diurnal,("Overlay","mean","P05–P95")),("amplitude",amp,("Daily",))):
            en=generic_figure_interpretation(self.df,fig,route,domain="Temperature",column=col,args=args)
            for lang in ("de","es","ru"):
                text=generic_figure_interpretation(self.df,fig,route,domain="Temperature",column=col,args=args,locale=lang)
                self.assertNotEqual(text,en)
                self.assertTrue(text)
        from plotly.io import to_json
        base,note=ridgeline_figure(self.df,col,"°C","Dry-bulb temperature")
        for lang in ("de","es","ru"):
            fig,text=ridgeline_figure(self.df,col,"°C","Dry-bulb temperature",locale=lang)
            self.assertEqual(to_json(base),to_json(fig))
            self.assertNotEqual(text,note)

    def test_moisture_distribution_and_occurrence(self):
        from epw_climate_analyzer.extended_visualization import occurrence_table,occurrence_figure
        for col in ("dew_point_temperature_c","wet_bulb_temperature_c"):
            heat=go.Figure(go.Heatmap(x=[1,2],y=[0,1],z=[[5.,10.],[15.,20.]]))
            heat.update_layout(xaxis_title="Month",yaxis_title="Hour of day")
            occurrence=occurrence_figure(occurrence_table(self.df,col,[0,5,10,15,20,25],basis="Hours"),"°C","Hours")
            for route,fig,args in (("Histogram",self.fig,("all",)),("Duration curve",self.fig,("all",)),("Heat map",heat,("month","Hour of day","Mean")),("occurrence",occurrence,("Hours","Mean"))):
                en=generic_figure_interpretation(self.df,fig,route,domain="Temperature",column=col,args=args)
                for lang in ("de","es","ru"):
                    text=generic_figure_interpretation(self.df,fig,route,domain="Temperature",column=col,args=args,locale=lang)
                    self.assertNotEqual(text,en)
                    self.assertTrue(text)

class AtmosphericAndGermanPresentationTests(unittest.TestCase):
    def test_atmospheric_registry_narration_and_chart_identity(self):
        from epw_climate_analyzer.i18n.explorer import ATMOSPHERIC_QUANTITIES, option_label
        from epw_climate_analyzer.i18n.scientific import quantity_label
        from epw_climate_analyzer.i18n import tr
        from epw_climate_analyzer.i18n.locale import SUPPORTED_LOCALES
        self.assertEqual(len(ATMOSPHERIC_QUANTITIES),10)
        index=pd.date_range("2024-01-01",periods=48,freq="h")
        for label,(column,unit,key) in ATMOSPHERIC_QUANTITIES.items():
            df=pd.DataFrame({column:[10.,20.,30.]*16},index=index)
            fig=go.Figure(go.Scatter(x=["Jan","Feb"],y=[10.,20.],name="Mean"))
            fig.update_layout(title=label+" · Monthly · Mean")
            for locale in SUPPORTED_LOCALES:
                translated=tr("source_parity.atmosphere_"+key,locale=locale)
                self.assertEqual(option_label(label,locale),translated)
                self.assertEqual(quantity_label(column,locale),translated)
                self.assertEqual(admitted_locale(df,column,"Time series / Profile",locale),locale)
                if locale=="en":
                    continue
                note=profile_interpretation(df,fig,"profile",domain="Atmospheric context",column=column,locale=locale)
                histogram=generic_figure_interpretation(df,fig,"Histogram",domain="Atmospheric context",column=column,locale=locale)
                self.assertIn(translated,note)
                self.assertIn(translated,histogram)
                self.assertIn("20,0",note)
                self.assertNotIn("lux",note)
                self.assertNotIn("Mean ",histogram)
                localized=go.Figure(fig)
                mark_explorer(localized,locale=locale,quantity=label,chart_type="Time series / Profile",period="Monthly",representation="Mean")
                mark_narrative(localized,locale)
                apply_explorer_display(localized)
                self.assertIn(translated,localized.layout.title.text)
                self.assertEqual(list(localized.data[0].y),[10.,20.])
                self.assertEqual(list(localized.data[0].x),["Jan","Feb"])

    def test_german_catalogue_wording(self):
        from epw_climate_analyzer.i18n import tr
        self.assertEqual(tr("overview.label_188",locale="de"),"heizdominiert")
        self.assertIn("offenen Marker",tr("ground.note_profiles",locale="de"))
        self.assertIn("erhöhten Wasserdampfgehalt",tr("finding.humidity.w",locale="de",hours="48"))
        self.assertIn("Oberflächenkondensation",tr("finding.humidity.cond",locale="de",surface="12",hours="48"))
        self.assertIn("grobe Orientierung",tr("psych.report.summary",locale="de",zone="A",hours="20",share="10",tagged="30",total="40"))
        solar=tr("solar.screen_note",locale="de",hours="419",temperature="24",irradiance="300",records="419")
        self.assertIn("419 Stunden",solar)
        self.assertIn("über 24 °C",solar)
        self.assertIn("über 300 W/m²",solar)

    def test_shared_overlay_legend_below_plot(self):
        from epw_climate_analyzer.timeseries import OverlaySeries, build_overlay_figure, overlay_legend_layout
        from epw_climate_analyzer.chart_presentation import ChartPresentationSettings, _space_bottom_legends
        index=pd.date_range("2024-01-01",periods=48,freq="h")
        df=pd.DataFrame({"dry_bulb_temperature_c":[10.,20.,30.]*16},index=index)
        fig,_=build_overlay_figure(df,[OverlaySeries("Außenlufttemperatur","dry_bulb_temperature_c","°C","Native")],index[0],index[-1]+pd.Timedelta(hours=1))
        self.assertEqual(fig.layout.legend.y,overlay_legend_layout()["y"])
        self.assertLess(fig.layout.legend.y,0)
        values=list(fig.data[0].y)
        _space_bottom_legends(fig,ChartPresentationSettings(),12)
        self.assertEqual(fig.layout.legend.yref,"container")
        self.assertEqual(fig.layout.legend.yanchor,"bottom")
        self.assertGreater(fig.layout.margin.b,0)
        self.assertEqual(list(fig.data[0].y),values)


if __name__=="__main__":
    unittest.main()
