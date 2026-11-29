import unittest
import numpy as np
import pandas as pd
import plotly.io as pio
import json
from epw_climate_analyzer.p3_comfort import CLASSES,EDGES,COLORS
from epw_climate_analyzer.utci_presentation import stress_heatmap,duration_figure,stress_codes
from epw_climate_analyzer.utci_findings import paired_threshold_figure,paired_delta_figure
from epw_climate_analyzer.i18n.utci import display,sensitivity_display,shown,note
from epw_climate_analyzer.i18n.explorer import apply_explorer_display
def physical(f):
    return [{k:t[k] for k in ("x","y","z","customdata","colorscale","zmin","zmax","marker","line") if k in t} for t in json.loads(pio.to_json(f))["data"]]
class TestUTCI(unittest.TestCase):
    def setUp(self):
        idx=pd.date_range("2024-01-01",periods=12,freq="h")
        self.df=pd.DataFrame(index=idx);self.df.attrs["canonical_native_interval_minutes"]=60
        self.v=pd.DataFrame({"Open sun":[-41,-40,-27,-13,0,9,26,32,38,46,48,np.nan],"Direct-beam shade":[-42,-41,-28,-14,-1,8,25,31,37,45,47,np.nan]},index=idx)
    def test_exact_classes_and_arrays(self):
        self.assertEqual(list(stress_codes(EDGES)),list(range(9)))
        raw=self.v["Open sun"].to_numpy().reshape(2,6)
        for loc in ("en","de","es","ru"):
            f=stress_heatmap(list(range(6)),list(range(2)),raw,title="UTCI")
            before=physical(f)
            f,n=display(f,self.df,self.v,"heatmap",loc,exposure="Open sun");apply_explorer_display(f)
            self.assertEqual(before,physical(f))
            self.assertIn(shown("Open sun",loc),n)
            if loc!="en":
                self.assertIn(shown(CLASSES[0],loc),f.data[0].colorbar.ticktext[0])
                self.assertEqual(f.layout.meta["ige_i18n_interpretation_locale"],loc)
    def test_pair_and_duration(self):
        for loc in ("en","de","es","ru"):
            for view,make in (("utci_pair_delta",lambda:paired_delta_figure(self.df,self.v)),("utci_pair_stress",lambda:paired_threshold_figure(self.df,self.v)),("duration",lambda:duration_figure(self.v,1.,"UTCI duration curve"))):
                f=make();before=physical(f);f,n=display(f,self.df,self.v,view,loc);apply_explorer_display(f)
                self.assertEqual(before,physical(f));self.assertTrue(n)
    def test_sensitivity(self):
        for loc in ("en","de","es","ru"):
            for axis in ("Temperature–wind","Temperature–radiant offset","Wind–radiant offset"):
                f=stress_heatmap([0,1],[0,1],np.array([[9.,26.],[32.,np.nan]]));before=physical(f)
                f,n=sensitivity_display(f,axis,loc,rh=65.);apply_explorer_display(f)
                self.assertEqual(before,physical(f));self.assertIn("65",n)
