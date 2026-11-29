"""Independent upstream equivalence, boundary and isolation tests for HF2."""
from concurrent.futures import ThreadPoolExecutor
import math
import time
import unittest
from unittest.mock import patch
import numpy as np
import pandas as pd
import pvlib
from epw_climate_analyzer.solar_spa_reproducibility import solar_position,_scalar_atan2,_scalar_asin,_scalar_atan,_scalar_tan,_scalar_acos,isotropic_total_irradiance
from epw_climate_analyzer.solar import add_solar_position_for_site,surface_irradiance_components

def check_position(got,expected):
    pd.testing.assert_index_equal(got.index,expected.index)
    assert list(got.columns)==list(expected.columns)
    for field in got:
        a,b=got[field].to_numpy(),expected[field].to_numpy()
        if field=="azimuth":
            residual=(a-b+180.)%360.-180.
            np.testing.assert_allclose(residual,0.,rtol=0,atol=2e-10)
        else:
            np.testing.assert_allclose(a,b,rtol=0,atol=2e-10)

class SolarSpaReproducibilityTests(unittest.TestCase):
    def test_atan2_broadcast_quadrant_and_signed_zero(self):
        y=np.array([-0.,0.,1.,-1.,np.inf,-np.inf,np.nan])[:,None]
        x=np.array([-0.,0.,1.,-1.,np.inf,-np.inf])
        actual=_scalar_atan2(y,x)
        expected=np.array([[math.atan2(float(a),float(b)) for b in x] for a in y[:,0]])
        np.testing.assert_array_equal(actual,expected)
        self.assertTrue(np.signbit(actual[0,1]))
        self.assertEqual(_scalar_atan2(0.,-0.),math.pi)

    def test_scalar_inverse_trigonometry_domains(self):
        values=np.array([-np.inf,-1.01,-1.,-.5,-0.,0.,.5,1.,1.01,np.inf,np.nan])
        expected_asin=np.array([math.asin(float(v)) if -1.<=v<=1. else math.nan for v in values])
        expected_atan=np.array([math.atan(float(v)) for v in values])
        np.testing.assert_array_equal(_scalar_asin(values),expected_asin)
        np.testing.assert_array_equal(_scalar_atan(values),expected_atan)
        self.assertTrue(np.signbit(_scalar_asin(-0.)))
        self.assertTrue(np.signbit(_scalar_atan(-0.)))
        self.assertTrue(np.isnan(_scalar_asin(1.01)))
        self.assertEqual(_scalar_atan(np.inf),math.pi/2)

    def test_scalar_tangent_domains(self):
        values=np.array([-np.inf,-1.01,-1.,-.5,-0.,0.,.5,1.,1.01,np.inf,np.nan])
        expected=np.array([math.tan(float(v)) if math.isfinite(v) else math.nan for v in values])
        np.testing.assert_array_equal(_scalar_tan(values),expected)
        self.assertTrue(np.signbit(_scalar_tan(-0.)))
        self.assertTrue(np.isnan(_scalar_tan(np.inf)))

    def test_scalar_acos_labelled_domain(self):
        index=pd.date_range("2025-01-01",periods=7,freq="h",tz="UTC")
        values=pd.Series([-1.01,-1.,-.5,0.,1.,1.01,np.nan],index=index,name="projection")
        actual=_scalar_acos(values)
        expected=pd.Series([math.acos(float(v)) if -1.<=v<=1. else math.nan for v in values],index=index,name="projection")
        pd.testing.assert_series_equal(actual,expected,check_exact=True)
        self.assertEqual(_scalar_acos(-1.),math.pi)

    def test_independent_upstream_poa_equivalence(self):
        idx=pd.date_range("2025-01-01",periods=721,freq="h",tz="UTC")
        position=pvlib.solarposition.get_solarposition(idx,47.,15.,altitude=350.)
        zen=position.apparent_zenith;az=position.azimuth
        g=np.maximum(0.,np.cos(np.deg2rad(zen)))
        dni=pd.Series(np.where(g>0.,500.,0.),index=idx)
        ghi=600.*g;dhi=100.*g
        ghi.iloc[8]=np.nan
        for tilt,orientation in ((0.,0.),(35.,120.),(90.,180.),(90.,270.)):
            for albedo in (0.,.2,1.,pd.Series(np.linspace(0.,1.,len(idx)),index=idx)):
                args=dict(surface_tilt=tilt,surface_azimuth=orientation,solar_zenith=zen,solar_azimuth=az,dni=dni,ghi=ghi,dhi=dhi,albedo=albedo)
                before=pvlib.irradiance.get_total_irradiance(**args)
                actual=isotropic_total_irradiance(**args)
                pd.testing.assert_index_equal(before.index,actual.index)
                self.assertEqual(list(before.columns),list(actual.columns))
                np.testing.assert_array_equal(before.isna(),actual.isna())
                np.testing.assert_allclose(before.to_numpy(),actual.to_numpy(),rtol=0,atol=2e-9,equal_nan=True)
                self.assertEqual(actual.to_numpy().tobytes(),isotropic_total_irradiance(**args).to_numpy().tobytes())
        with self.assertRaisesRegex(ValueError,"isotropic"):
            isotropic_total_irradiance(model="perez")

    def test_reference_spa_equivalence_and_timing(self):
        cases=[
            (pd.date_range("2025-01-01",periods=8760,freq="h",tz="Europe/Vienna"),47.07,15.44,350.),
            (pd.date_range("2024-01-01",periods=8784,freq="h",tz="UTC"),-33.86,151.21,12.),
            (pd.date_range("2024-06-20",periods=144,freq="10min",tz="UTC"),78.2,15.6,20.),
            (pd.date_range("2025-03-20",periods=288,freq="5min",tz="UTC"),0.,0.,0.),
            (pd.date_range("2025-12-21",periods=144,freq="10min",tz="Asia/Kolkata"),28.6,77.2,216.),
        ]
        for idx,lat,lon,elev in cases:
            start=time.perf_counter()
            expected=pvlib.solarposition.get_solarposition(idx,lat,lon,altitude=elev)
            old_seconds=time.perf_counter()-start
            start=time.perf_counter()
            got=solar_position(idx,lat,lon,elev)
            new_seconds=time.perf_counter()-start
            check_position(got,expected)
            self.assertEqual(got.to_numpy().tobytes(),solar_position(idx,lat,lon,elev).to_numpy().tobytes())
            print(f"SPA records={len(idx)} lat={lat} original={old_seconds:.6f}s scoped={new_seconds:.6f}s",flush=True)

    def test_actual_solar_and_poa_equivalence(self):
        idx=pd.date_range("2025-06-20",periods=144,freq="10min",tz="UTC")
        lat,lon,elev=47.,15.,350.
        original=pvlib.solarposition.get_solarposition(idx,lat,lon,altitude=elev)
        g=np.maximum(0.,np.cos(np.deg2rad(original.apparent_zenith.to_numpy())))
        raw=pd.DataFrame({"global_horizontal_radiation_wh_m2":600.*g,
            "direct_normal_radiation_wh_m2":np.where(g>0,500.,0.),
            "diffuse_horizontal_radiation_wh_m2":100.*g},index=idx)
        raw.iloc[5,0]=np.nan
        actual=add_solar_position_for_site(raw,latitude=lat,longitude=lon,elevation_m=elev)
        reference=raw.copy()
        for key,col in (("solar_apparent_zenith_deg","apparent_zenith"),("solar_azimuth_deg","azimuth"),("solar_elevation_deg","apparent_elevation")):
            reference[key]=original[col]
        for tilt,az in ((0.,0.),(35.,120.),(90.,180.),(90.,270.)):
            a=surface_irradiance_components(actual,tilt,az)
            b=surface_irradiance_components(reference,tilt,az)
            np.testing.assert_array_equal(a.isna().to_numpy(),b.isna().to_numpy())
            np.testing.assert_allclose(a.to_numpy(),b.to_numpy(),rtol=0,atol=2e-9,equal_nan=True)

    def test_pvlib_and_numpy_remain_unmodified_under_concurrent_calls(self):
        import pvlib.spa as spa
        before=(np.arctan2,spa.np,spa.solar_position_numpy,spa.geocentric_sun_right_ascension,pvlib.solarposition.spa_python,pvlib.solarposition.get_solarposition)
        idx=pd.date_range("2025-06-21",periods=24,freq="h",tz="UTC")
        expected=pvlib.solarposition.get_solarposition(idx,47.,15.,altitude=350.)
        def run(_):
            check_position(solar_position(idx,47.,15.,350.),expected)
            return solar_position(idx,47.,15.,350.).to_numpy().tobytes()
        with ThreadPoolExecutor(max_workers=3) as executor:
            results=list(executor.map(run,range(6)))
        self.assertEqual(len(set(results)),1)
        self.assertEqual(before,(np.arctan2,spa.np,spa.solar_position_numpy,spa.geocentric_sun_right_ascension,pvlib.solarposition.spa_python,pvlib.solarposition.get_solarposition))
        pd.testing.assert_frame_equal(expected,pvlib.solarposition.get_solarposition(idx,47.,15.,altitude=350.),check_exact=True)

    def test_unqualified_pvlib_version_fails_closed(self):
        with patch.object(pvlib,"__version__","0.0"):
            with self.assertRaisesRegex(RuntimeError,"qualified pvlib"):
                solar_position(pd.date_range("2025-01-01",periods=1,tz="UTC"),47.,15.,350.)

if __name__=="__main__":unittest.main()
