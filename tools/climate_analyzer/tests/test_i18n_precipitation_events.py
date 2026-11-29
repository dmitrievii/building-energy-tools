import unittest
import numpy as np
import pandas as pd
import plotly.graph_objects as go
from epw_climate_analyzer import p4_extremes as p
from epw_climate_analyzer.cumulative_resources import extensive_profile
from epw_climate_analyzer.p4_ui import event_timeline_figure
from epw_climate_analyzer.event_severity import bubble_figure
from epw_climate_analyzer.i18n.precipitation_events import spell_display,accumulation_display,idf_display
from epw_climate_analyzer.i18n.explorer import apply_explorer_display

class E5B(unittest.TestCase):
    def setUp(self):
        idx=pd.date_range("2024-01-01",periods=24*7,freq="h")
        self.df=pd.DataFrame({p.P:np.repeat([1.,1.,0.,0.,0.,2.,0.],24),
            "precipitation_duration_min":30.},index=idx)
        self.df.attrs["canonical_native_interval_minutes"]=60
    def parity(self,a,b):
        self.assertEqual(len(a.data),len(b.data))
        for x,y in zip(a.data,b.data):
            np.testing.assert_array_equal(x.x,y.x)
            np.testing.assert_array_equal(np.asarray(x.y,dtype=float),np.asarray(y.y,dtype=float))
    def test_annual(self):
        for c in (p.P,"precipitation_duration_min"):
            en,_=extensive_profile(self.df,c)
            for loc in ("de","es","ru"):
                f,n=extensive_profile(self.df,c,locale=loc)
                self.parity(en,f);self.assertTrue(n)
                self.assertEqual(f.layout.meta["ige_i18n_interpretation_locale"],loc)
    def test_spells(self):
        d,w,a=p.wet_dry_events(self.df,1.,2)
        for wet,table in ((True,w),(False,a)):
            for style,builder in (("timeline",lambda:event_timeline_figure(table,d["sum"],unit="days",threshold=1.,above=wet,quantity="Daily precipitation [mm]")),
                                  ("intensity",lambda:bubble_figure(table,unit="days",threshold=1.,above=wet,quantity="Daily precipitation [mm]")),
                                  ("distribution",lambda:go.Figure(go.Bar(x=table.duration.value_counts().index,y=table.duration.value_counts().values)))):
                for loc in ("de","es","ru"):
                    baseline=builder();f,n=spell_display(builder(),table,style,wet,1.,2,loc)
                    self.parity(baseline,f);self.assertNotIn("K·d",n);self.assertTrue(n)
                    apply_explorer_display(f)
    def test_windows_and_blocks(self):
        data=self.df.drop(self.df.index[30])
        for h in (None,24):
            v=p.cumulative_precipitation(data) if h is None else p.rolling_windows(data,p.P,h,total=True,nonnegative=True)
            for loc in ("de","es","ru"):
                baseline=go.Figure(go.Scatter(x=v.index,y=v))
                f,n=accumulation_display(go.Figure(baseline),data,v,loc,window=h)
                self.parity(baseline,f);self.assertTrue(n)
    def test_idf_display(self):
        t=pd.DataFrame({"year":[2010,2011],"intensity_mm_h":[2.,3.],"duration_h":[1.,1.],"return_period_y":[1.5,3.]})
        for loc in ("de","es","ru"):
            a=go.Figure(go.Scatter(x=t.return_period_y,y=t.intensity_mm_h,name="1 h",customdata=t.year))
            f,n=idf_display(go.Figure(a),t,loc);self.parity(a,f);self.assertTrue(n)
