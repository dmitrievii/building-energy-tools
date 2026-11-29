import unittest
import numpy as np
import pandas as pd
import plotly.graph_objects as go
from epw_climate_analyzer.i18n.precipitation_explorer import COLUMNS,finding
from epw_climate_analyzer.i18n.explorer import class_label,mark_explorer,apply_explorer_display,explorer_locale,option_label
from epw_climate_analyzer.i18n.scientific import admitted_locale,quantity_label
from epw_climate_analyzer.profile_interpretation import generic_figure_interpretation,profile_interpretation
class E5CExplorer(unittest.TestCase):
    def setUp(self):
        idx=pd.date_range("2024-01-01",periods=72,freq="h")
        self.df=pd.DataFrame({c:np.tile([0.,1.,2.],24) for c in COLUMNS},index=idx)
        self.df.attrs["canonical_native_interval_minutes"]=60
    def test_quantity_first(self):
        for c in COLUMNS:
            for loc in ("de","es","ru"):
                self.assertEqual(admitted_locale(self.df,c,"Histogram",loc),loc)
                f=go.Figure(go.Bar(x=[0,1,2],y=[24,24,24]))
                note=generic_figure_interpretation(self.df,f,"histogram",domain="",column=c,args=("all",),locale=loc)
                self.assertIn(quantity_label(c,loc),note)
                self.assertNotEqual(note,generic_figure_interpretation(self.df,f,"histogram",domain="",column=c,args=("all",)))
    def test_zero_and_coordinates(self):
        for loc in ("de","es","ru"):
            for name in ("Dry (= 0)","Snow-free (= 0)"):
                self.assertNotEqual(class_label(name,loc),name)
            f=go.Figure(go.Bar(x=["Jan"],y=[24.],name="Dry (= 0)"))
            mark_explorer(f,locale=loc,quantity="Liquid precipitation depth",chart_type="Monthly occurrence classes")
            apply_explorer_display(f)
            self.assertEqual(list(f.data[0].y),[24.])
            self.assertEqual(f.data[0].name,class_label("Dry (= 0)",loc))
    def test_precipitation_navigation_admission(self):
        for loc in ("en","de","es","ru"):
            state={"climate_analyzer_navigation":"Precipitation and Snow","_ige_i18n_locale":loc}
            self.assertEqual(explorer_locale(state),loc)
            for name in ("Histogram","Heat map","Time series / Profile"):
                self.assertEqual(option_label(name,explorer_locale(state)),option_label(name,loc))
            if loc!="en":self.assertNotEqual(option_label("Heat map",explorer_locale(state)),"Heat map")
