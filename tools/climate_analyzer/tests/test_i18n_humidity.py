"""E1A: quantity-specific humidity narratives from unchanged scientific data."""
import unittest
import pandas as pd
import plotly.graph_objects as go
from epw_climate_analyzer.i18n.scientific import admitted_locale,HUMIDITY_COLUMNS,quantity_label
from epw_climate_analyzer.i18n.humidity import physical_context
from epw_climate_analyzer.profile_interpretation import generic_figure_interpretation
from epw_climate_analyzer.i18n.explorer import mark_explorer,apply_explorer_display
from epw_climate_analyzer.i18n.scientific import mark_narrative
from epw_climate_analyzer.p6_report import snapshot
from epw_climate_analyzer.figure_interpretation_contract import validate_snapshot_content

class HumidityLocaleTests(unittest.TestCase):
    def setUp(self):
        self.df=pd.DataFrame({
            "dry_bulb_temperature_c":[10.,20.,30.]*16,
            "relative_humidity_pct":[90.,50.,35.]*16,
            "humidity_ratio_g_kg":[5.,8.,12.]*16,
            "moist_air_enthalpy_kj_kg":[20.,40.,70.]*16,
            "specific_volume_m3_kg":[.8,.85,.9]*16,
            "moist_air_density_kg_m3":[1.25,1.18,1.12]*16,
            "atmospheric_station_pressure_pa":[98000.,99000.,100000.]*16,
        },index=pd.date_range("2024-01-01",periods=48,freq="h"))
        self.df.attrs["canonical_native_interval_minutes"]=60.
    def test_quantity_context(self):
        for locale in ("de","es","ru"):
            for col in ("relative_humidity_pct","humidity_ratio_g_kg","moist_air_enthalpy_kj_kg"):
                self.assertIn("16",physical_context(self.df,col,locale))
            for col in HUMIDITY_COLUMNS:
                self.assertTrue(physical_context(self.df,col,locale))
                self.assertNotEqual(quantity_label(col,locale),col)
    def test_ordinary_chart_narratives(self):
        for col in HUMIDITY_COLUMNS:
            fig=go.Figure(go.Scatter(x=["Jan","Feb","Mar"],y=self.df[col].iloc[:3],name="Mean"))
            heat=go.Figure(go.Heatmap(x=[1,2],y=[0,1],z=[[1.,2.],[3.,4.]]))
            heat.update_layout(xaxis_title="Month",yaxis_title="Hour of day")
            for route,f,args in (("Time series / Profile",fig,()),("Histogram",fig,("all",)),("Duration curve",fig,("all",)),("Monthly boxplot",fig,()),("Monthly violin plot",fig,()),("Heat map",heat,("month","Hour of day","Mean"))):
                en=generic_figure_interpretation(self.df,f,route,domain="Humidity",column=col,args=args)
                for locale in ("de","es","ru"):
                    self.assertEqual(admitted_locale(self.df,col,route,locale),locale)
                    text=generic_figure_interpretation(self.df,f,route,domain="Humidity",column=col,args=args,locale=locale)
                    self.assertNotEqual(text,en)
                    self.assertTrue(text)
                    copy=go.Figure(f)
                    mark_explorer(copy,locale=locale,quantity=quantity_label(col,"en"),chart_type=route)
                    mark_narrative(copy,locale)
                    apply_explorer_display(copy)
                    self.assertTrue(validate_snapshot_content(snapshot(copy,{"page":"Humidity"},text)))
if __name__=="__main__":
    unittest.main()
