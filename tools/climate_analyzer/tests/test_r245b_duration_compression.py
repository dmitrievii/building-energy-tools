"""Exact empirical duration reduction, geometry and CSV roundtrip."""
import numpy as np
import pandas as pd
import pytest
import plotly.graph_objects as go
from epw_climate_analyzer import duration_compression as k
from epw_climate_analyzer import charts,extended_visualization as ev,aggregations as agg
from epw_climate_analyzer.exporting import figure_to_dataframe
Q="dry_bulb_temperature_c"

@pytest.fixture(autouse=True)
def small_fixture(monkeypatch):
    monkeypatch.setattr(k,"MIN_ROWS",1)

@pytest.mark.parametrize("ascending",[True,False])
@pytest.mark.parametrize("axis",["duration_hours","probability"])
@pytest.mark.parametrize("minutes",[10,60,1440])
def test_exact_rank_and_export(ascending,axis,minutes):
    values=np.repeat([-11.3,-.1,0.,.3,25.7],[70,5,20,1,100]).astype(float)
    values[10]=np.nan
    idx=pd.date_range("2020-01-01",periods=len(values),freq=f"{minutes}min",tz="UTC")
    df=pd.DataFrame({Q:values},index=idx)
    df.attrs["canonical_native_interval_minutes"]=minutes
    raw=agg.duration_curve(df,Q,ascending)
    fig=charts.duration_chart(df,Q,"Duration","°C",ascending) if axis=="duration_hours" else ev.probability_figure(df,Q,"°C",ascending)
    trace=fig.data[0];meta=trace.meta["r245b_duration"]
    assert meta["count"]==len(raw)
    assert len(trace.y)<=2*df[Q].nunique()
    expected=raw.duration_hours.to_numpy() if axis=="duration_hours" else raw.exceedance_fraction.to_numpy()*100
    actual=figure_to_dataframe(go.Figure(fig.to_dict()))
    assert np.array_equal(actual.x,expected)
    assert np.array_equal(actual.y,raw[Q])
    assert np.array_equal(actual.point,np.arange(len(raw)))
    assert np.array_equal(np.interp(expected,trace.x,trace.y),raw[Q])
    assert trace.x[-1]==expected[-1]
    fig.add_scatter(x=[0],y=[1],name="Quantiles")
    assert len(figure_to_dataframe(fig))==len(raw)+1

def test_probability_reference_counts_without_physical_duration():
    df=pd.DataFrame({Q:np.repeat([1.,2.,3.],100)},index=pd.date_range("1900-01-01",periods=300,freq="D"))
    fig=ev.probability_figure(df,Q,"°C",record_counts=True)
    table=figure_to_dataframe(fig)
    raw=agg.duration_curve(df,Q,record_counts=True)
    assert np.array_equal(table.x,raw.exceedance_fraction.to_numpy()*100)
    assert np.array_equal(table.y,raw[Q])
    assert fig.data[0].meta["r245b_duration"]["interval_hours"] is None

@pytest.mark.parametrize("values",[np.arange(100,dtype=float),np.repeat(3.,100),np.r_[np.arange(100.),np.inf]])
def test_economic_fallback_and_constant(values):
    df=pd.DataFrame({Q:values},index=pd.date_range("2020-01-01",periods=len(values),freq="h"))
    raw=agg.duration_curve(df,Q)
    reduced,contract=k.vertices(raw,Q,"duration_hours")
    if np.all(values==3):
        assert len(reduced)==2 and contract["count"]==100
    else:assert reduced is raw and contract is None

def test_no_approximate_equality():
    values=np.repeat([1.,np.nextafter(1.,2.),2.],100)
    raw=pd.DataFrame({Q:values,"rank_hour":np.arange(1,301),"duration_hours":np.arange(1,301,dtype=float)})
    reduced,contract=k.vertices(raw,Q,"duration_hours")
    assert len(reduced)==6 and len(np.unique(reduced[Q]))==3

def test_invalid_rank_or_coordinate_rejected():
    raw=pd.DataFrame({Q:np.ones(100),"rank_hour":np.arange(1,101),"duration_hours":np.arange(1,101,dtype=float)})
    raw.loc[50,"duration_hours"]=50.5
    assert k.vertices(raw,Q,"duration_hours")[1] is None
