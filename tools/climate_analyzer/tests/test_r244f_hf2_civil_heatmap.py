"""R2.44F HF2: civil heatmap labels must never localize synthetic midnights."""
import numpy as np
import pandas as pd
import pytest
from epw_climate_analyzer.aggregations import (
    temporal_heatmap_matrix,HEATMAP_COMPARE_HOUR,HEATMAP_COMPARE_YEAR,
)
from epw_climate_analyzer.charts import temporal_heatmap_chart

Q="dry_bulb_temperature_c"

@pytest.mark.parametrize("zone,first,last,missing",[
    ("America/Sao_Paulo","2018-11-03","2018-11-05","2018-11-04"),
    ("Africa/Cairo","2024-04-25","2024-04-27","2024-04-26"),
    ("Pacific/Apia","2011-12-29","2011-12-31","2011-12-30"),
    ("America/Havana","2024-11-02","2024-11-04","2024-11-03"),
    ("Europe/Vienna","2024-03-30","2024-04-01","2024-03-31"),
    ("UTC","2024-03-30","2024-04-01","2024-03-31"),
    (None,"2024-03-30","2024-04-01","2024-03-31"),
])
def test_local_calendar_axis_preserves_gaps_and_values(zone,first,last,missing):
    # Local 01:00 is a genuine observation on both endpoints. In positive
    # offset zones the corresponding UTC date may differ.
    idx=pd.DatetimeIndex([pd.Timestamp(first+" 01:00",tz=zone),
                          pd.Timestamp(last+" 01:00",tz=zone)])
    df=pd.DataFrame({Q:[-3.,7.]},index=idx)
    original=df.copy(deep=True)
    daily=temporal_heatmap_matrix(df,Q,"day",HEATMAP_COMPARE_HOUR,"Mean")
    assert list(daily.columns)==[first,missing,last]
    assert daily.loc[1,first]==-3 and daily.loc[1,last]==7
    assert daily[missing].isna().all()
    pd.testing.assert_frame_equal(df,original)
    fig=temporal_heatmap_chart(df,Q,"day",HEATMAP_COMPARE_HOUR,"Mean","Temperature","°C")
    assert fig.data
    for group in ("week","month"):
        matrix=temporal_heatmap_matrix(df,Q,group,HEATMAP_COMPARE_HOUR,"Mean")
        assert np.isfinite(matrix.to_numpy()).any()
        assert matrix.loc[1].dropna().min()>=-3
        assert matrix.loc[1].dropna().max()<=7
    interannual=temporal_heatmap_matrix(df,Q,"day",HEATMAP_COMPARE_YEAR,"Mean")
    assert sorted(interannual.stack().tolist())==[-3.,7.]
    pd.testing.assert_frame_equal(df,original)

def test_week_axis_crosses_nonexistent_monday_midnight():
    # Nepal advanced its civil clock by 15 minutes on 1986-01-01.
    # A missing midnight at an endpoint must not affect weekly labels either.
    idx=pd.DatetimeIndex(["1986-01-01 01:00","1986-01-13 01:00"],tz="Asia/Kathmandu")
    df=pd.DataFrame({Q:[1.,3.]},index=idx)
    assert list(temporal_heatmap_matrix(df,Q,"day",HEATMAP_COMPARE_HOUR).columns)[0]=="1986-01-01"
    matrix=temporal_heatmap_matrix(df,Q,"week",HEATMAP_COMPARE_HOUR)
    assert list(matrix.columns)==["1986-W01","1986-W02","1986-W03"]
    assert matrix.loc[1,"1986-W01"]==1
    assert np.isnan(matrix.loc[1,"1986-W02"])
    assert matrix.loc[1,"1986-W03"]==3

def test_ambiguous_local_hour_keeps_both_observations():
    idx=pd.date_range("2024-10-27 00:00",periods=5,freq="h",tz="Europe/Vienna")
    df=pd.DataFrame({Q:[0.,1.,2.,4.,5.]},index=idx)
    before=df.copy()
    matrix=temporal_heatmap_matrix(df,Q,"day",HEATMAP_COMPARE_HOUR,"Mean")
    assert matrix.loc[2,"2024-10-27"]==3.
    pd.testing.assert_frame_equal(df,before)
