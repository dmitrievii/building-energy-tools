import unittest
import numpy as np
import pandas as pd
import plotly.graph_objects as go
from epw_climate_analyzer import p4_extremes as p
from epw_climate_analyzer.p4_ui import snow_calendar_chart
from epw_climate_analyzer.extended_visualization import climate_summary_table,climate_summary_figure
from epw_climate_analyzer.i18n.precipitation_final import freeze_display,climate_display
from epw_climate_analyzer.i18n.explorer import apply_explorer_display
class E5D(unittest.TestCase):
    def setUp(self):
        idx=pd.date_range("2024-01-01",periods=24*31,freq="h")
        self.df=pd.DataFrame({p.T:np.tile([2.,-2.,2.],248),p.P:1.,p.SNOW:5.},index=idx)
        self.df.attrs["canonical_native_interval_minutes"]=60
    def test_calendar_leap_and_unknown(self):
        s=pd.Series([1.,0.,np.nan],index=pd.date_range("2024-01-01",periods=3,freq="D"))
        en,_=snow_calendar_chart(s,2024)
        for loc in ("de","es","ru"):
            f,n=snow_calendar_chart(s,2024,locale=loc)
            for x,y in zip(en.data,f.data):np.testing.assert_array_equal(x.z,y.z)
            self.assertEqual(np.isfinite(f.data[1].z).sum(),364)
            self.assertTrue(n);apply_explorer_display(f)
    def test_freeze(self):
        for cycles,t in ((False,p.freeze_thaw_days(self.df)),(True,p.freeze_thaw_cycles(self.df))):
            a=go.Figure(go.Bar(x=[1],y=[2.]))
            for loc in ("de","es","ru"):
                f,n=freeze_display(go.Figure(a),t,loc,cycles=cycles)
                np.testing.assert_array_equal(f.data[0].y,a.data[0].y)
                self.assertTrue(n);apply_explorer_display(f)
    def test_climate_physical_geometry(self):
        t=climate_summary_table(self.df)
        for style in ("Walter–Lieth diagram","Climograph","Temperature–precipitation loop"):
            a=climate_summary_figure(t,style)
            for loc in ("de","es","ru"):
                f,n=climate_display(climate_summary_figure(t,style),t,style,loc)
                for x,y in zip(a.data,f.data):
                    np.testing.assert_array_equal(np.asarray(x.x,dtype=object),np.asarray(y.x,dtype=object)) if style!="Temperature–precipitation loop" else np.testing.assert_array_equal(x.x,y.x)
                    if x.y is not None:np.testing.assert_array_equal(np.asarray(x.y,dtype=float),np.asarray(y.y,dtype=float))
                self.assertEqual(a.layout.yaxis.range,f.layout.yaxis.range)
                self.assertTrue(n);apply_explorer_display(f)
