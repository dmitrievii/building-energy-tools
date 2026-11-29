import unittest
import numpy as np
import pandas as pd
import plotly.express as px
from epw_climate_analyzer.precipitation import annual_precipitation_indices,snow_season_indices
from epw_climate_analyzer.directional_climate import directional_table,directional_figure
from epw_climate_analyzer.i18n.precipitation_indices import table_labels,trend_display,directional_display
class E5CIndices(unittest.TestCase):
    def setUp(self):
        idx=pd.date_range("2024-01-01",periods=72,freq="h")
        self.df=pd.DataFrame({"liquid_precipitation_depth_mm":1.,"snow_depth_cm":5.,
            "wind_speed_m_s":2.,"wind_direction_deg":90.},index=idx)
        self.df.attrs["canonical_native_interval_minutes"]=60
    def test_trends(self):
        for snow,table in ((False,annual_precipitation_indices(self.df)),(True,snow_season_indices(self.df))):
            x="season_start_year" if snow else "year"
            metric="snow_cover_days" if snow else "precipitation_total_mm"
            for locale in ("de","es","ru"):
                base=px.line(table,x=x,y=metric);f,n=trend_display(px.line(table,x=x,y=metric),table,metric,locale,snow=snow)
                np.testing.assert_array_equal(base.data[0].y,f.data[0].y)
                self.assertEqual(set(table.columns),set(table_labels(table,locale,snow=snow)))
                self.assertTrue(n)
    def test_direction(self):
        radial="Wind-driven rain exposure"
        t=directional_table(self.df,radial=radial,colour=radial)
        for locale in ("de","es","ru"):
            a=directional_figure(t,radial,radial,"Rain")
            f,n=directional_display(directional_figure(t,radial,radial,"Rain"),t,locale)
            np.testing.assert_array_equal(a.data[0].r,f.data[0].r)
            np.testing.assert_array_equal(a.data[0].theta,f.data[0].theta)
            self.assertTrue(n)
