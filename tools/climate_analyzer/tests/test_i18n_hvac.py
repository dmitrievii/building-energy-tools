import unittest,json
import numpy as np
import pandas as pd
from epw_climate_analyzer import p3_comfort as p
from epw_climate_analyzer.hvac_findings import conditioning_monthly_figure,conditioning_summary,economizer_stages,economizer_stages_figure
from epw_climate_analyzer.i18n.hvac import conditioning_display,economizer_display,shown,msg,table_display
from epw_climate_analyzer.i18n.explorer import apply_explorer_display
from epw_climate_analyzer.p66_catalogue import Diagram,HVAC
from epw_climate_analyzer.p66_render import make_figure
from epw_climate_analyzer.p6_report_structure import CATALOG,standard_figure
def physical(f):
    return [{k:t[k] for k in ("x","y","z","customdata","marker","line") if k in t} for t in json.loads(f.to_json())["data"]]
class TestHVAC(unittest.TestCase):
    def setUp(self):
        idx=pd.date_range("2024-01-01",periods=96,freq="30min")
        self.df=pd.DataFrame({p.T:np.tile([5.,20.,30.,np.nan],24),p.W:np.tile([2.,6.,14.,6.],24),p.SV:.85,"moist_air_enthalpy_kj_kg":np.tile([15.,45.,65.,45.],24)},index=idx)
        self.df.attrs["canonical_native_interval_minutes"]=30
        self.params=dict(airflow=1000.,heat=20.,cool=26.,w_low=4.,w_high=9.)
        self.q=p.ventilation_loads(self.df,**self.params)
    def test_conditioning(self):
        self.assertEqual(conditioning_summary(self.df,self.q)["Valid hours"],36.)
        for loc in ("en","de","es","ru"):
            f=conditioning_monthly_figure(self.df,self.q);before=physical(f)
            f,note=conditioning_display(f,self.df,self.q,loc,**self.params);apply_explorer_display(f)
            self.assertEqual(before,physical(f))
            self.assertIn(msg("boundary",loc),note)
            self.assertIn(shown("Sensible heating",loc),f.data[0].name)
    def test_economizer(self):
        tab=economizer_stages(self.df)
        self.assertEqual(tab["Hours"].tolist(),[36.,24.,24.])
        for loc in ("en","de","es","ru"):
            f=economizer_stages_figure(tab);before=physical(f)
            f,note=economizer_display(f,self.df,loc);apply_explorer_display(f)
            self.assertEqual(before,physical(f))
            self.assertEqual(table_display(tab,loc).iloc[0,1],36.)
            self.assertIn("24",note)
    def test_standard_atlas_parity(self):
        for loc in ("en","de","es","ru"):
            ctx={"ige_locale":loc}
            for id,kind in (("hvac_energy","vent_load"),("hvac_economizer","economizer_stages")):
                entry=next(e for e in CATALOG if e[0]==id)
                f,note=standard_figure(entry,self.df,ctx)
                g,other=make_figure(Diagram(id,HVAC,entry[2],kind),self.df,ctx)
                apply_explorer_display(f);apply_explorer_display(g)
                self.assertEqual(physical(f),physical(g))
                self.assertEqual(note,other)
