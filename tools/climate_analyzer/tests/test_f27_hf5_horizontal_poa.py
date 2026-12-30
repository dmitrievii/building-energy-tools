import numpy as np
import pandas as pd
import pytest
from epw_climate_analyzer.solar import surface_irradiance_components

G="global_horizontal_radiation_wh_m2"
D="diffuse_horizontal_radiation_wh_m2"
N="direct_normal_radiation_wh_m2"
T="poa_global_wh_m2"
B="poa_direct_wh_m2"
S="poa_sky_diffuse_wh_m2"
R="poa_ground_diffuse_wh_m2"

def frame():
    return pd.DataFrame({G:[925.,200.,30.,0.,20.,np.nan,10.],
        D:[100.,100.,10.,0.,5.,0.,20.],N:[900.,400.,200.,0.,100.,0.,50.],
        "solar_apparent_zenith_deg":[30.,60.,89.999,110.,91.,45.,45.],
        "solar_azimuth_deg":[180.,90.,180.,0.,180.,180.,180.]})

@pytest.mark.parametrize("az",[0.,90.,180.,270.])
def test_horizontal_identity(az):
    df=frame()
    before=df.copy(deep=True)
    p=surface_irradiance_components(df,0.,az)
    np.testing.assert_array_equal(p[T].iloc[:5],df[G].iloc[:5])
    np.testing.assert_array_equal(p[B].iloc[:5],(df[G]-df[D]).iloc[:5])
    np.testing.assert_array_equal(p[S].iloc[:5],df[D].iloc[:5])
    assert (p[R].iloc[:5]==0).all()
    assert p.iloc[5:].isna().all().all()
    assert p.attrs["poa_invalid_intervals"]==2
    pd.testing.assert_frame_equal(df,before)

@pytest.mark.parametrize("az",[0.,90.,180.,270.])
def test_continuity_and_energy_closure(az):
    df=frame()
    zero=surface_irradiance_components(df,0.,az)
    near=surface_irradiance_components(df,1e-6,az)
    np.testing.assert_allclose(zero[T],near[T],atol=2e-5,rtol=0,equal_nan=True)
    for tilt in (1.,30.,90.):
        p=surface_irradiance_components(df,tilt,az)
        np.testing.assert_allclose(p[T],p[B]+p[S]+p[R],atol=1e-10,rtol=0,equal_nan=True)
        assert np.isfinite(p.iloc[:5]).all().all()
        assert (p.iloc[:5]>=0).all().all()
        assert p.iloc[5:].isna().all().all()

def test_closed_source_matches_original_pvlib():
    from epw_climate_analyzer.solar_spa_reproducibility import isotropic_total_irradiance
    df=frame().iloc[:3].copy()
    df[G]=df[D]+df[N]*np.cos(np.deg2rad(df.solar_apparent_zenith_deg))
    for tilt in (0.,1.,45.,90.):
        p=surface_irradiance_components(df,tilt,180.)
        ref=isotropic_total_irradiance(surface_tilt=tilt,surface_azimuth=180.,
            solar_zenith=df.solar_apparent_zenith_deg,solar_azimuth=df.solar_azimuth_deg,
            dni=df[N],ghi=df[G],dhi=df[D],albedo=.2)
        np.testing.assert_allclose(p[T],ref["poa_global"],rtol=0,atol=1e-9)


def test_real_graz_epw_hourly_and_monthly_identity():
    import csv
    import gzip
    from pathlib import Path
    from epw_climate_analyzer.solar import add_solar_position_for_site
    fixture=Path(__file__).parent/"fixtures/f26_hf1/graz_tmyx.epw.gz"
    with gzip.open(fixture,"rt",encoding="utf-8-sig") as stream:
        rows=list(csv.reader(stream))[8:]
    assert len(rows)==8760
    idx=pd.DatetimeIndex([pd.Timestamp(2001,int(r[1]),int(r[2]))+
        pd.Timedelta(hours=int(r[3])-1,minutes=30) for r in rows])
    df=pd.DataFrame({G:[float(r[13]) for r in rows],
                     N:[float(r[14]) for r in rows],
                     D:[float(r[15]) for r in rows]},index=idx)
    df=add_solar_position_for_site(df,latitude=46.9806,longitude=15.44,
                                   elevation_m=363.,utc_offset_hours=1.)
    p=surface_irradiance_components(df,0.,180.)
    valid=p[T].notna()
    assert valid.sum()>8700
    np.testing.assert_array_equal(p.loc[valid,T],df.loc[valid,G])
    pd.testing.assert_series_equal(p[T].groupby(idx.month).sum(),
        df[G].where(valid).groupby(idx.month).sum(),check_names=False)
    print("HF5_GRAZ",int(valid.sum()),p.attrs)
