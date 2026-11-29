"""E8D source-preserving sun-path masks and report routing."""
import unittest,json
import numpy as np
import pandas as pd
from epw_climate_analyzer.solar import add_solar_position_for_site
from epw_climate_analyzer.sun_path_views import sunpath_figure
from epw_climate_analyzer.p66_catalogue import Diagram,SHADE,GEOMETRY,catalogue,FULL
from epw_climate_analyzer.p66_render import make_figure
from epw_climate_analyzer.p6_report_structure import available_catalog,standard_figure
from epw_climate_analyzer.i18n.shading_integration import atlas_title,msg,mask_key
from epw_climate_analyzer.i18n.explorer import apply_explorer_display
from epw_climate_analyzer.figure_interpretation_contract import validate_figure_interpretation
from epw_climate_analyzer.solar_shading import shaded_fraction
from epw_climate_analyzer.i18n.sunpath import msg as sun_msg

def masks(fig):
    return [t for t in fig.data if isinstance(t.meta,dict) and t.meta.get("direct_sun_shading_mask")]
def physical(fig):
    return [{k:t[k] for k in ("x","y","r","theta","z","customdata","marker","line","legendgroup") if k in t} for t in json.loads(fig.to_json())["data"]]
class ShadingIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        idx=pd.date_range("2025-06-02",periods=48,freq="h",tz="Europe/Vienna")
        cls.df=add_solar_position_for_site(pd.DataFrame({"dry_bulb_temperature_c":25.,"direct_normal_radiation_wh_m2":300.,"global_horizontal_radiation_wh_m2":200.,"diffuse_horizontal_radiation_wh_m2":80.},index=idx),latitude=48.2,longitude=16.4,elevation_m=200)
    def test_mask_projections_and_locale(self):
        for style,inverted in (("2D",False),("2D",True),("Technical",False)):
            ref,ref_note=sunpath_figure(self.df,style,inverted=inverted,shading_geometry=GEOMETRY)
            for loc in ("en","de","es","ru"):
                fig,note=sunpath_figure(self.df,style,inverted=inverted,shading_geometry=GEOMETRY,locale=loc)
                apply_explorer_display(fig)
                self.assertEqual(physical(ref),physical(fig))
                self.assertEqual(fig.layout.title.text,msg(mask_key(style,inverted),loc))
                self.assertIn(msg("mask_method",loc),note)
                self.assertTrue(validate_figure_interpretation(fig,note,require_binding=True))
                for i,t in enumerate(masks(fig)):
                    self.assertEqual(t.name,sun_msg("mask"+str(i),loc))
                    v=np.asarray(t.customdata,dtype=float)
                    v=v[np.isfinite(v).all(axis=1)]
                    if len(v):
                        np.testing.assert_allclose(v[:,2],100*shaded_fraction(v[:,0],v[:,1],**GEOMETRY),atol=1e-12)
                        self.assertTrue((np.cos(np.deg2rad(v[:,0]-GEOMETRY["facade"]))*np.cos(np.deg2rad(v[:,1]))>0).all())
                d=Diagram("mask",SHADE,"Mask","shading_sunpath",args=(style,inverted))
                atlas,a_note=make_figure(d,self.df,{"ige_locale":loc})
                self.assertEqual(physical(atlas),physical(fig))
                self.assertEqual(a_note,note)
                if loc!="en":self.assertEqual(atlas_title(d,loc),fig.layout.title.text)
    def test_standard_reference(self):
        entry=next(e for e in available_catalog(self.df,{}) if e[0]=="shading_sunpath")
        for loc in ("en","de","es","ru"):
            f,n=standard_figure(entry,self.df,{"ige_locale":loc})
            direct,note=sunpath_figure(self.df,"2D",shading_geometry=GEOMETRY,locale=loc)
            self.assertEqual(physical(f),physical(direct))
            self.assertEqual(n,note)
    def test_catalogue_registration(self):
        entries=catalogue(self.df,{},FULL)
        self.assertEqual(len([d for d in entries if d.kind=="shading_sunpath" and d.status=="available"]),3)
