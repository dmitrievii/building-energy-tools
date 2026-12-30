import numpy as np
import pandas as pd
from epw_climate_analyzer.surface_radiation_views import explorer_plane
from epw_climate_analyzer.monthly_radiation import SOURCE_FIELDS

def test_horizontal_source_default_and_partial_coverage():
    g,d,n=(SOURCE_FIELDS[k] for k in ("GHI","DHI","DNI"))
    df=pd.DataFrame({g:[925.,200.,300.],d:[100.,250.,np.nan],n:[900.,400.,np.nan]})
    data,labels=explorer_plane(df)
    assert labels[0]=="Global horizontal radiation"
    assert "Direct normal radiation" in labels
    assert "Ground-reflected POA" not in labels
    pd.testing.assert_series_equal(data[g],df[g])
    np.testing.assert_allclose(data["poa_direct_wh_m2"],[825.,np.nan,np.nan],equal_nan=True)
    data,labels=explorer_plane(df[[g]])
    assert labels==["Global horizontal radiation"]

def test_oriented_quantities_keep_reference_dni():
    g,d,n=(SOURCE_FIELDS[k] for k in ("GHI","DHI","DNI"))
    df=pd.DataFrame({g:[925.],d:[100.],n:[900.],
        "solar_apparent_zenith_deg":[30.],"solar_azimuth_deg":[180.]})
    data,labels=explorer_plane(df,90.,0.)
    assert labels[0]=="Total POA"
    assert "Ground-reflected POA" in labels
    assert "Direct normal radiation" in labels
    pd.testing.assert_series_equal(data[n],df[n])
