"""E8A exact geometry, sensitivity and shared Atlas locale qualification."""
import unittest,json
from unittest.mock import patch
import numpy as np
import pandas as pd
from epw_climate_analyzer.architectural_shading import window_geometry_3d,comparison_figure
from epw_climate_analyzer.shading_sketch import window_shading_sketch
from epw_climate_analyzer.shading_findings import shading_mask_interpretation
from epw_climate_analyzer.solar_shading import shaded_fraction
from epw_climate_analyzer.threshold_sensitivity import shading_geometry_figure
from epw_climate_analyzer.p66_catalogue import Diagram,GEOMETRY
from epw_climate_analyzer.p66_render import make_figure
from epw_climate_analyzer.i18n.shading_geometry import msg

LOCALES=("en","de","es","ru")
G=dict(GEOMETRY,overhang=.6,left_fin=.2,right_fin=.8)
def physical(fig):
    g=json.loads(fig.to_json())
    return [{k:t[k] for k in ("x","y","z","i","j","k","customdata","line","marker","color","colorscale","zmin","zmax","fill","fillcolor") if k in t} for t in g["data"]]
def fixture():
    idx=pd.date_range("2020-06-01",periods=3,freq="h")
    return pd.DataFrame({"solar_azimuth_deg":[180.,220.,180.],"solar_apparent_zenith_deg":[45.,40.,110.]},index=idx)
def ledger(frame,*,albedo=None,**g):
    direct=np.array([400.,600.,0.]);total=direct+100.
    lost=direct*shaded_fraction(frame.solar_azimuth_deg,90-frame.solar_apparent_zenith_deg,**g)
    return pd.DataFrame({"Unshaded direct":direct,"Unshaded total":total,"Intercepted direct":lost,"Shaded total (direct-only)":total-lost},index=frame.index)

class GeometryLocaleTests(unittest.TestCase):
    def test_preview_and_comparison(self):
        for builder in (lambda l:window_geometry_3d(locale=l,**G),lambda l:window_shading_sketch(locale=l,**G),lambda l:comparison_figure([("Current geometry",G)],205.,45.,energy=[(250.,550.)],locale=l)):
            ref=builder("en")
            for locale in LOCALES:
                f=builder(locale)
                self.assertEqual(physical(f),physical(ref))
                if locale!="en":self.assertNotEqual(f.layout.title.text,ref.layout.title.text)
        for locale in LOCALES:
            note=shading_mask_interpretation(G,locale=locale)
            self.assertTrue(all(v in note for v in ("20°","45°","70°")))
    def test_sweep(self):
        df=fixture()
        with patch("epw_climate_analyzer.solar_shading.shading_ledger",side_effect=ledger):
            for quantity in ("remaining","intercepted","total_percent","direct_percent"):
                ref,note=shading_geometry_figure(df,[0.,.6],[0.,.6],geometry=G,quantity=quantity,candidate=(.6,.6))
                for locale in LOCALES:
                    fig,text=shading_geometry_figure(df,[0.,.6],[0.,.6],geometry=G,quantity=quantity,candidate=(.6,.6),locale=locale)
                    self.assertEqual(physical(fig),physical(ref))
                    self.assertIn(msg("diamond",locale),text)
                    self.assertIn(msg("asymmetric",locale),text)
                    if locale!="en":self.assertNotEqual(text,note)
    def test_atlas_preview(self):
        df=fixture()
        d=Diagram("e8_mask","Shading analysis","Window geometry","shading_mask")
        for locale in LOCALES:
            f,note=make_figure(d,df,{"ige_locale":locale})
            self.assertEqual(physical(f),physical(window_shading_sketch(locale=locale,**GEOMETRY)))
            self.assertEqual(note,shading_mask_interpretation(GEOMETRY,locale=locale))
