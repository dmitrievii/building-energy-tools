"""E3C-Q ground correction against the previous independent numerical method."""
import math,unittest
import numpy as np
import pandas as pd
from epw_climate_analyzer.ground_temperature import (fit_annual_harmonic,monthly_ground_profile,
    damping_depth_m,_month_bounds_days,MONTH_LABELS)

def phase(idx):
    fraction=(idx.dayofyear.to_numpy(dtype=float)-1.+idx.hour.to_numpy(dtype=float)/24.
              +idx.minute.to_numpy(dtype=float)/1440.+idx.second.to_numpy(dtype=float)/86400.)
    return 2.*np.pi*fraction/np.where(idx.is_leap_year,366.,365.)

def legacy_fit(s):
    v=s.dropna();p=phase(v.index)
    design=np.column_stack([np.ones(len(v)),np.sin(p),np.cos(p)])
    return np.linalg.lstsq(design,v.to_numpy(dtype=float),rcond=None)[0]

def legacy_profile(coefficients,z,soil):
    mean,sin_c,cos_c=coefficients;omega=2.*math.pi/365.
    p=z/damping_depth_m(*soil);a=np.exp(-p)
    cols=[]
    for t1,t2 in _month_bounds_days():
        s=(np.cos(omega*t1-p)-np.cos(omega*t2-p))/(omega*(t2-t1))
        c=(np.sin(omega*t2-p)-np.sin(omega*t1-p))/(omega*(t2-t1))
        cols.append(mean+a*(sin_c*s+cos_c*c))
    return np.column_stack(cols)

class DeterministicGroundTests(unittest.TestCase):
    def cases(self):
        for start,end in (("2025-01-01","2026-01-01"),("2024-01-01","2025-01-01"),
                          ("2023-01-01","2025-01-01")):
            idx=pd.date_range(start,end,freq="h",inclusive="left",tz="UTC")
            p=phase(idx)
            v=9.7-2.7*np.sin(p)-10.2*np.cos(p)+1.4*np.sin(np.arange(len(p))*.11)
            s=pd.Series(v,index=idx);yield s
            missing=s.copy();missing.iloc[::13]=np.nan;yield missing
            # Unequal sampling density and irregular subdaily timestamp offsets.
            reduced=s.iloc[np.arange(len(s))%7!=2].copy()
            reduced.index=reduced.index+pd.to_timedelta(np.arange(len(reduced))%23,unit="min")
            yield reduced
        idx=pd.date_range("2025-01-01",periods=365,freq="D")
        yield pd.Series(12.5,index=idx)
        yield pd.Series(np.linspace(-4.,23.,len(idx)),index=idx).iloc[:300]

    def test_independent_lapack_and_analytical_reference(self):
        z=np.array([0.,.1,.25,.5,1.,2.,5.,15.,50.])
        for series in self.cases():
            h=fit_annual_harmonic(series)
            coefficients=[h.mean_c,h.sin_c,h.cos_c]
            old=legacy_fit(series)
            np.testing.assert_allclose(coefficients,old,rtol=0,atol=2e-10)
            for soil in ((2.,2000.,1000.),(.1,500.,300.),(10.,3500.,3000.)):
                f=monthly_ground_profile(h,z,*soil)
                self.assertEqual(list(f.columns),MONTH_LABELS)
                np.testing.assert_allclose(f.to_numpy(),legacy_profile(old,z,soil),rtol=0,atol=3e-10)
                self.assertEqual(f.to_numpy().tobytes(),monthly_ground_profile(h,z,*soil).to_numpy().tobytes())
    def test_original_short_window_rejection(self):
        idx=pd.date_range("2025-01-01",periods=299,freq="D")
        with self.assertRaisesRegex(ValueError,"300 represented calendar days"):
            fit_annual_harmonic(pd.Series(10.,index=idx))
if __name__=="__main__":unittest.main()
