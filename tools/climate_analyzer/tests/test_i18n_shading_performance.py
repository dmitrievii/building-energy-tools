"""E8B common irradiation ledger and eight-orientation multilingual qualification."""
import unittest,json
import numpy as np
import pandas as pd
from test_shading_r27 import observations,GEOMETRY
from epw_climate_analyzer.shading_findings import monthly_shading_result,orientation_shading_result
from epw_climate_analyzer.p66_catalogue import Diagram,SHADE
from epw_climate_analyzer.p66_render import make_figure
from epw_climate_analyzer.p6_report_structure import CATALOG,standard_figure
from epw_climate_analyzer.i18n.shading_performance import msg,orientation_table_display

def arrays(f):
    return [{k:t[k] for k in ("x","y","z","marker","line","customdata") if k in t} for t in json.loads(f.to_json())["data"]]

class PerformanceLocaleTests(unittest.TestCase):
    def test_scientific_and_report_parity(self):
        df=observations()
        for kind,builder,entry_id in (("shading_irradiation",monthly_shading_result,"shading_energy"),("shading_orientation",orientation_shading_result,"shading_orientation")):
            ref,ref_note,ref_table=builder(df,geometry=GEOMETRY)
            entry=next(e for e in CATALOG if e[0]==entry_id)
            for loc in ("en","de","es","ru"):
                fig,note,table=builder(df,geometry=GEOMETRY,locale=loc)
                pd.testing.assert_frame_equal(table,ref_table)
                self.assertEqual(arrays(fig),arrays(ref))
                if loc!="en":self.assertNotEqual(note,ref_note)
                d=Diagram("e8_"+kind,SHADE,kind,kind)
                atlas,a_note=make_figure(d,df,{"ige_locale":loc})
                std,s_note=standard_figure(entry,df,{"ige_locale":loc})
                self.assertEqual(arrays(fig),arrays(atlas))
                self.assertEqual(arrays(fig),arrays(std))
                self.assertEqual(note,a_note)
                self.assertEqual(note,s_note)
            if kind=="shading_irradiation":
                np.testing.assert_allclose(ref_table["Shaded total (direct-only)"]+ref_table["Intercepted direct"],ref_table["Unshaded total"],atol=1e-12)
            else:
                self.assertEqual(len(ref_table),8)
                for loc in ("en","de","es","ru"):self.assertEqual(orientation_table_display(ref_table,loc).shape,ref_table.shape)
    def test_zero_devices_and_unknown_temperature(self):
        df=observations().drop(columns=["dry_bulb_temperature_c"])
        for loc in ("en","de","es","ru"):
            fig,note,table=orientation_shading_result(df,geometry=dict(GEOMETRY,overhang=0.),locale=loc)
            self.assertIn(msg("none_total",loc),note)
            f,n,t=orientation_shading_result(df,geometry=GEOMETRY,locale=loc)
            np.testing.assert_allclose(t.unknown_temperature_intercepted_kwh_m2,t.intercepted_direct_kwh_m2)
            self.assertEqual(len(f.data),4)
