"""E9C selected energy, physical wind duration, and cross-locale invariance."""
import unittest,json
from types import SimpleNamespace
import numpy as np
import pandas as pd
from epw_climate_analyzer.comparison import ClimateDataset
from epw_climate_analyzer.comparison_solar_wind import *
from epw_climate_analyzer.comparison_profiles import profile_result,duration_result
from epw_climate_analyzer.solar import surface_irradiance_series
from epw_climate_analyzer.p6_report import snapshot
from epw_climate_analyzer.figure_interpretation_contract import validate_snapshot_content

def climate(name,minutes,missing=False):
    n=60//minutes;idx=pd.date_range("2024-06-21",periods=24*n,freq=f"{minutes}min")
    hours=idx.hour.to_numpy()
    day=(hours>=6)&(hours<18)
    az=np.where(day,90.+(hours-6)*15.,0.)
    elev=np.where(day,45.,-5.)
    speed=np.repeat([0.,2.,4.,np.nan],6*n)
    direction=np.repeat([0.,90.,np.nan,270.],6*n)
    df=pd.DataFrame({G:np.where(day,300./n,0.),D:np.where(day,250./n,0.),F:np.where(day,100./n,0.),"solar_elevation_deg":elev,"solar_apparent_zenith_deg":90.-elev,"solar_azimuth_deg":az,V:speed,A:direction,"dry_bulb_temperature_c":20.,"humidity_ratio_g_kg":8.,"moist_air_enthalpy_kj_kg":40.},index=idx)
    if missing:df[G]=np.nan
    df.attrs["canonical_native_interval_minutes"]=minutes
    return ClimateDataset(name,name,"fixture",SimpleNamespace(location=SimpleNamespace(city=name,country="AT",latitude=47.,longitude=15.,elevation_m=300.)),df,[])
def physical(fig):
    return [{k:t[k] for k in ("x","y","z","r","theta","marker","line","width","colorscale","customdata") if k in t} for t in json.loads(fig.to_json())["data"]]
class TestSolarWindComparison(unittest.TestCase):
    def setUp(self):self.c=[climate("A",60),climate("B",15),climate("C",30,True)]
    def test_energy_duration_and_missing(self):
        tab=energy_table(self.c,G)
        self.assertAlmostEqual(tab.loc[6,"A"],3.6);self.assertAlmostEqual(tab.loc[6,"B"],3.6)
        self.assertTrue(np.isnan(tab.loc[6,"C"]));self.assertTrue(np.isnan(tab.loc[1,"A"]))
        fig,note=irradiance_duration_result(self.c,G)
        self.assertEqual(fig.data[0].x[-1],24.);self.assertEqual(fig.data[1].x[-1],24.)
        self.assertEqual(max(fig.data[0].y),max(fig.data[1].y))
        self.assertEqual(len(fig.data[2].x),0)
    def test_poa_authority(self):
        for c in self.c:
            t,h=poa_values(c,[0.,90.],[0.,180.])
            for tilt in t.index:
                for az in t.columns:
                    expected=surface_irradiance_series(c.data,tilt,az,albedo=.2).sum(min_count=1)/1000.
                    np.testing.assert_allclose(t.loc[tilt,az],expected,equal_nan=True)
            self.assertEqual(h,0. if c.display_name=="C" else 24.)
        f,n=poa_result(self.c,"matrix",tilts=[0.,90.],azimuths=[0.,180.])
        self.assertTrue(np.isnan(f.data[2].z).all())
    def test_rose_and_sun(self):
        f,n=wind_rose_result(self.c)
        for i,c in enumerate(self.c):
            tab=directional_class_table(c.data)
            self.assertEqual(tab.attrs["valid_hours"],6.)
            self.assertEqual(sum(sum(t.r) for t in f.data[i*7:i*7+7]),6.)
        f,n=wind_rose_result(self.c,"Percentage")
        self.assertAlmostEqual(sum(sum(t.r) for t in f.data[:7]),100.)
        f,n=sun_result(self.c,"Overlay",["06-21"])
        self.assertEqual(len(f.data),3)
        self.assertEqual(max(f.data[0].y),45.)
        f,n=sun_result(self.c,"Overlay",["03-21"])
        self.assertTrue(all(len(t.x)==0 for t in f.data))
    def test_locale_arrays_and_report(self):
        builds=[lambda l:energy_result(self.c,G,"Overlay","A",locale=l),lambda l:energy_result(self.c,D,"Difference to reference","A",locale=l),lambda l:irradiance_duration_result(self.c,G,locale=l),lambda l:sun_result(self.c,"Small multiples",["06-21"],locale=l),lambda l:poa_result(self.c,"facade",locale=l),lambda l:poa_result(self.c,"matrix",tilts=[0.,90.],azimuths=[0.,180.],locale=l),lambda l:wind_rose_result(self.c,"Percentage",locale=l),lambda l:profile_result(self.c,V,"mean","Overlay","A",locale=l),lambda l:duration_result(self.c,V,locale=l)]
        for build in builds:
            f,n=build("en")
            for loc in ("en","de","es","ru"):
                g,note=build(loc)
                self.assertEqual(physical(f),physical(g))
                if loc!="en":self.assertNotEqual(n,note)
                self.assertTrue(validate_snapshot_content(snapshot(g,{"page":"Compare Climates","capture locale":loc},note)))
