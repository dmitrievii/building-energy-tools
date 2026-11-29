"""E8C temporal shading exact arrays and shared Atlas interpretation."""
import unittest,json
import numpy as np
import pandas as pd
from test_shading_r27 import observations,GEOMETRY
from epw_climate_analyzer.shading_calendar import shading_frame,calendar_result,profiles_result,OCCURRENCE,shading_statistics
from epw_climate_analyzer.shading_temporal import AREA,ENERGY,REDUCTION,temporal_shading_tables,rose_result,TOTAL_DEVICE
from epw_climate_analyzer.p66_catalogue import Diagram,SHADE
from epw_climate_analyzer.p66_render import make_figure
from epw_climate_analyzer.shading_findings import shading_temporal_interpretation
def physical(f):
    graph=json.loads(f.to_json())
    return [{k:t[k] for k in ("x","y","z","r","theta","customdata","colorscale","zmin","zmax","marker","line") if k in t} for t in graph["data"]]
class TemporalLocaleTests(unittest.TestCase):
    def compare(self,build,diagram,df):
        en,n,t=build("en")
        for locale in ("en","de","es","ru"):
            fig,note,table=build(locale)
            self.assertEqual(physical(fig),physical(en))
            pd.testing.assert_frame_equal(table,t)
            if locale!="en":self.assertNotEqual(note,n)
            atlas,a_note=make_figure(diagram,df,{"ige_locale":locale})
            self.assertEqual(physical(atlas),physical(fig))
            self.assertEqual(a_note,note)
    def test_calendar_profiles_roses(self):
        df=observations()
        for metric in (AREA,OCCURRENCE,ENERGY,REDUCTION):
            frame=shading_frame(df,geometry=GEOMETRY,metric=metric)
            for period in ("day","week","month"):
                for stat in shading_statistics(frame,metric,period,"Hour of day"):
                    args=(metric,period,"Hour of day",stat,TOTAL_DEVICE)
                    self.compare(lambda l:calendar_result(frame,metric,period,"Hour of day",stat,locale=l),Diagram("e8c",SHADE,metric,"shading_calendar",args=args),df)
            if metric in (AREA,OCCURRENCE):
                self.compare(lambda l:profiles_result(frame,metric,[6],locale=l),Diagram("e8p",SHADE,metric,"shading_profiles",args=(metric,)),df)
            if metric!=OCCURRENCE:
                monthly,cells=temporal_shading_tables(df,geometry=GEOMETRY,metric=metric)
                self.compare(lambda l:rose_result(monthly,metric,year=2026,locale=l),Diagram("e8r",SHADE,metric,"shading_temporal",args=(metric,"Monthly rose",2026,TOTAL_DEVICE)),df)
    def test_occurrence_duration_and_zero_denominator(self):
        from epw_climate_analyzer.shading_calendar import EVENT,ENERGY_COLUMN,DENOM
        idx=pd.date_range("2026-06-01",periods=4,freq="15min")
        frame=pd.DataFrame({EVENT:[100.,0.,100.,np.nan],ENERGY_COLUMN:[0.,0.,np.nan,0.],DENOM:[0.,0.,np.nan,0.]},index=idx)
        frame.attrs["canonical_native_interval_minutes"]=15.
        note=shading_temporal_interpretation(frame,OCCURRENCE,threshold=80.)
        self.assertIn("0.5 h",note)
        self.assertIn("66.7%",note)
        self.assertIn("undefined",shading_temporal_interpretation(frame,REDUCTION))
