"""R2.39 native reference heatmaps; no artificial time records."""
from dataclasses import replace
import numpy as np
import pandas as pd
import pytest
from epw_climate_analyzer.measured_canonical import project,admission,normalized_export
from epw_climate_analyzer.measured_science import Field
from epw_climate_analyzer.temporal_filtering import with_time_basis,CHRONOLOGICAL,CALENDAR_PROFILE
from epw_climate_analyzer.charts import temporal_heatmap_chart
from epw_climate_analyzer.chart_presentation import ChartPresentationSettings,apply_chart_presentation

def make(res,labels,values,quantity="dry_bulb_temperature_c",stat="mean",ref="Published UTC reference labels"):
    return Field("fixture",quantity,"°C" if quantity.endswith("_c") else "mm",stat,res,ref,
                 pd.Series(values,index=pd.to_datetime(labels,utc=True),dtype=float))

@pytest.mark.parametrize("res",["10min","hourly","daily","monthly"])
@pytest.mark.parametrize("basis",[CHRONOLOGICAL,CALENDAR_PROFILE])
def test_interannual_native_cells(res,basis):
    labels=["2020-01-01","2020-02-01","2022-01-01","2022-02-01"]
    f=make(res,labels,[0,2,4,np.nan]);x=with_time_basis(project(f),basis);p=admission(f,x)
    before=normalized_export(x,f)
    assert "Year" in p.heatmap_dimensions()
    m=p.heatmap_matrix_for(x,f.quantity,"Month","Year","Mean")
    assert list(m.index)==[2020,2021,2022] and list(m.columns)==list(range(1,13))
    assert m.loc[2020,1]==0 and m.loc[2020,2]==2 and m.loc[2022,1]==4
    assert m.loc[2021].isna().all() and np.isnan(m.loc[2022,2])
    assert normalized_export(x,f)==before
    assert p.heatmap_periods("Year")==(("Month",) if res=="monthly" else ("Day","Week","Month"))
    if res in ("daily","monthly","10min"):assert p.heatmap_dimensions()==("Year",)

def test_daily_leap_neutral_and_iso_week_53():
    f=make("daily",["2020-02-29","2020-03-01","2020-12-31","2021-01-01","2021-03-01"],[3,4,8,10,5])
    x=project(f);p=admission(f,x)
    m=p.heatmap_matrix_for(x,f.quantity,"Day","Year","Mean")
    assert m.loc[2020,60]==3 and m.loc[2020,61]==4 and m.loc[2021,61]==5
    assert np.isnan(m.loc[2021,60])
    w=p.heatmap_matrix_for(x,f.quantity,"Week","Year","Mean")
    assert w.loc[2020,53]==9 and np.isnan(w.loc[2021,53])

def test_hourly_day_geometry_and_week_month_aggregation():
    f=make("hourly",["2020-01-01T00:00Z","2020-01-01T01:00Z","2020-01-02T00:00Z","2021-01-01T00:00Z"],[1,2,3,7])
    x=project(f);p=admission(f,x)
    assert p.heatmap_dimensions()==("Hour of day","Year")
    d=p.heatmap_matrix_for(x,f.quantity,"Day","Hour of day","Mean")
    assert d.shape==(24,367) and d.loc[0,"2020-01-01"]==1
    m=p.heatmap_matrix_for(x,f.quantity,"Month","Hour of day","Mean")
    assert m.loc[0,"2020-01"]==2 and m.loc[0,"2021-01"]==7
    y=p.heatmap_matrix_for(x,f.quantity,"Month","Year","Maximum")
    assert y.loc[2020,1]==3 and y.loc[2021,1]==7
    for mode in ("Tiles","Contours"):
        fig=temporal_heatmap_chart(x,f.quantity,"month","Year","Maximum","Year comparison",f.unit,matrix_override=y)
        apply_chart_presentation(fig,ChartPresentationSettings(heatmap_mode=mode))
        assert list(fig.data[0].y)==[2020,2021]
        assert list(fig.data[0].x)==list(range(1,13))
        np.testing.assert_allclose(np.asarray(fig.data[0].z,dtype=float),y.to_numpy(),equal_nan=True)

def test_observed_extensive_totals_and_no_synthetic_hour():
    f=make("daily",["2020-01-01","2020-01-02","2020-02-01","2021-01-01"],[0,2,np.nan,4],
           "total_precipitation_depth_mm","sum")
    x=project(f);p=admission(f,x)
    assert "Total" in p.heatmap_statistics(f.quantity,"Month","Year")
    m=p.heatmap_matrix_for(x,f.quantity,"Month","Year","Total")
    assert m.loc[2020,1]==2 and m.loc[2021,1]==4 and np.isnan(m.loc[2020,2])
    with pytest.raises(ValueError):p.heatmap_matrix_for(x,f.quantity,"Day","Hour of day","Mean")

def test_approximate_and_annual_safety():
    f=make("hourly",["2020-01-01","2021-01-01"],[1,2],ref="approximate nearest-hour label")
    p=admission(f,project(f))
    assert p.heatmap_dimensions()==("Year",)
    f=replace(f,resolution="annual")
    p=admission(f,project(f))
    assert "Heat map" not in p.charts and p.heatmap_dimensions()==()
