import unittest,json
from types import SimpleNamespace
import numpy as np
import pandas as pd
from epw_climate_analyzer.comparison import ClimateDataset
from epw_climate_analyzer.comparison_profiles import *
from epw_climate_analyzer.p6_report import snapshot
from epw_climate_analyzer.figure_interpretation_contract import validate_snapshot_content

def climate(name,minutes,offset=0):
    idx=pd.date_range("2024-01-01",periods=48*60//minutes,freq=f"{minutes}min")
    t=np.repeat([10.,30.],24*60//minutes)+offset
    d=pd.DataFrame({T:t,W:8.+offset,H:40.+offset,"relative_humidity_pct":50.,"month_index":idx.month,"month_name":idx.strftime("%b"),"hour_of_day":idx.hour},index=idx)
    d.attrs["canonical_native_interval_minutes"]=minutes
    return ClimateDataset(name,name,"fixture",SimpleNamespace(location=SimpleNamespace(city=name,country="AT",latitude=47.,longitude=15.,elevation_m=300.)),d,[])
def physical(fig):
    return [{k:t[k] for k in ("x","y","z","marker","line","colorscale","customdata","fill","fillcolor") if k in t} for t in json.loads(fig.to_json())["data"]]
class TestComparisonProfiles(unittest.TestCase):
    def setUp(self):self.c=[climate("A",60),climate("B",15,2)]
    def test_duration_and_profile(self):
        f,n=duration_result(self.c,T)
        self.assertEqual(f.data[0].x[-1],48.)
        self.assertEqual(f.data[1].x[-1],48.)
        self.assertEqual(profile_table(self.c,T).loc[1,"B"]-profile_table(self.c,T).loc[1,"A"],2.)
        f,n=profile_result(self.c,T,"p95","Difference to reference","A")
        self.assertEqual(f.data[0].y[0],2.)
        f,n=profile_result(self.c,T,"max","Ranked summary","A")
        self.assertEqual(list(f.data[0].x),[30.,32.])
    def test_season_missing(self):
        self.c[0].data.loc[self.c[0].data.index[0],T]=np.nan
        f,n=season_result(self.c,18.,26.)
        self.assertTrue(np.isnan(f.data[0].z[0][0]))
        self.assertEqual(f.data[0].z[0][1],1.)
        self.assertEqual(f.data[0].z[1][0],-1.)
    def test_multilingual_shared_builders(self):
        builds=[lambda l:profile_result(self.c,T,"mean","Overlay","A",locale=l),lambda l:profile_result(self.c,W,"mean","Small multiples","A",locale=l),lambda l:profile_result(self.c,T,"max","Difference to reference","A",locale=l),lambda l:duration_result(self.c,H,locale=l),lambda l:box_result(self.c,T,"Compare climates for selected month",1,"A",locale=l),lambda l:heatmap_result(self.c,T,"month",locale=l),lambda l:heatmap_result(self.c,T,"month",reference="A",target="B",locale=l),lambda l:degree_result(self.c,"A",locale=l),lambda l:season_result(self.c,18.,26.,locale=l)]
        for build in builds:
            f,n=build("en")
            for loc in ("en","de","es","ru"):
                g,note=build(loc)
                self.assertEqual(physical(f),physical(g))
                if loc!="en":self.assertNotEqual(n,note)
                self.assertTrue(validate_snapshot_content(snapshot(g,{"page":"Compare Climates","capture locale":loc},note)))
    def test_psychrometric_projection(self):
        originals=[c.data.copy(deep=True) for c in self.c]
        for axes in ("T-d","i-d"):
            for rep in ("Points","Distribution grid","Climate contour"):
                f,n=psych_result(self.c,chart_type=axes,data_display=rep,reference_pressure_pa=95000.,show_givoni_overlay=rep=="Climate contour")
                for loc in ("de","es","ru"):
                    g,note=psych_result(self.c,chart_type=axes,data_display=rep,reference_pressure_pa=95000.,show_givoni_overlay=rep=="Climate contour",locale=loc)
                    self.assertEqual(physical(f),physical(g))
                    self.assertNotEqual(n,note)
        for c,d in zip(self.c,originals):pd.testing.assert_frame_equal(c.data,d)
