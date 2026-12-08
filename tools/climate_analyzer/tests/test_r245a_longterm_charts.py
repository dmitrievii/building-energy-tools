"""R2.45A exact reductions and selected-scope cache regression."""
import numpy as np
import pandas as pd
import pytest
from epw_climate_analyzer import longterm_chart_kernels as k
from epw_climate_analyzer import charts,aggregations as a,measured_memory as m,scientific_cache as cache
from epw_climate_analyzer.exporting import figure_to_dataframe
Q="dry_bulb_temperature_c"

def fixture(n=1200):
    idx=pd.date_range("2020-02-28",periods=n,freq="h",tz="Europe/Vienna")
    x=np.arange(n,dtype=float)
    frame=pd.DataFrame({Q:np.sin(x/10)*10},index=idx)
    frame.iloc[20:35,0]=np.nan
    frame.iloc[200,0]=100.
    frame.attrs["canonical_native_interval_minutes"]=60
    return frame

@pytest.mark.parametrize("weight",[1.,1/6,24.])
def test_histogram_exact_membership_and_conservation(weight):
    df=fixture();s=k.histogram(df,Q,40,weight)
    values=df[Q].dropna().to_numpy()
    counts=[]
    for i,r in s.iterrows():
        counts.append(np.count_nonzero((values>=r.left)&(values<=r.right if i==len(s)-1 else values<r.right)))
    assert np.array_equal(s["count"],counts)
    assert s["count"].sum()==len(values)
    assert s.weight.sum()==pytest.approx(len(values)*weight)
    assert len(s)==40

@pytest.mark.parametrize("values,expected",[
    ([1.],[1,1,1]),([1.,2.],[1,1.5,2]),([1.,2.,3.,4.],[1.5,2.5,3.5]),
    ([1.,2.,3.,4.,5.],[1.75,3,4.25]),
    ([0.,0.,0.,0.,100.],[0,0,25])])
def test_plotly_quartiles(values,expected):
    row,out=k._box_group(values)
    assert [row["q1"],row["median"],row["q3"]]==expected
    assert row["count"]==len(values)

def test_box_outliers_and_all_groups():
    df=fixture()
    summary,out=k.box_statistics(df,Q,True)
    assert summary["count"].sum()==df[Q].count()
    assert 100 in out.value.tolist()
    for r in summary.itertuples():
        assert r.minimum<=r.lower<=r.q1<=r.median<=r.q3<=r.upper<=r.maximum
    assert summary.period.tolist()==["Feb 2020","Mar 2020","Apr 2020"]

def test_compact_chart_and_export(monkeypatch):
    monkeypatch.setattr(k,"MIN_ROWS",1)
    df=fixture()
    h=charts.histogram_chart(df,Q,"Temperature histogram","°C",bins=40)
    assert h.data[0].type=="bar"
    table=figure_to_dataframe(h)
    assert len(table)==40 and table.record_count.sum()==df[Q].count()
    b=charts.monthly_box_chart(df,Q,"Temperature boxplot","°C")
    assert b.data[0].type=="box"
    table=figure_to_dataframe(b)
    boxes=table[table.trace_type=="box"]
    assert boxes.record_count.sum()==df[Q].count()
    assert table.loc[table.trace_type=="scattergl","y"].max()==100.

def test_exact_cache_value_and_interior_mask_identity(monkeypatch):
    monkeypatch.setattr(k,"MIN_ROWS",1)
    monkeypatch.setattr(m.memory,"container_memory",lambda:(128*m.MIB,1536*m.MIB))
    monkeypatch.setattr(cache,"_session_context",lambda:(None,None,False))
    class Source:pass
    ds=Source();state={"active_canonical_climate":ds}
    df=fixture();calls=[]
    def build():calls.append(1);return df[[Q]].copy()
    with m.operation("fixture",m.MIB,state=state):
        one=k.cached_frame(df,Q,"test",(),build)
        one.iloc[0,0]=-999.
        assert k.cached_frame(df,Q,"test",(),build).iloc[0,0]==df.iloc[0,0]
        changed=df.copy();changed.iloc[25,0]=5
        k.cached_frame(changed,Q,"test",(),build)
        k.cached_frame(df.drop(df.index[50]),Q,"test",(),build)
        k.cached_frame(df.drop(df.index[51]),Q,"test",(),build)
    assert len(calls)==4
    assert cache.inventory(state)["hits"]==1

@pytest.mark.parametrize("zone",[None,"UTC","Europe/Vienna","America/Sao_Paulo","Asia/Kathmandu"])
def test_vector_calendar_labels_match_original(zone):
    idx=pd.date_range("2018-10-28",periods=240,freq="h",tz=zone).insert(3,pd.NaT)
    expected=pd.Index(idx.strftime("%Y-%m-%d"),name="Date")
    pd.testing.assert_index_equal(a._chronological_heatmap_period_key(idx,"day"),expected)

def test_duration_preserves_all_ranks_and_values():
    df=fixture()
    for asc in (True,False):
        result=a.duration_curve(df,Q,ascending=asc)
        np.testing.assert_array_equal(result[Q],df[Q].dropna().sort_values(ascending=asc))
        np.testing.assert_array_equal(result.duration_hours,np.arange(1,len(result)+1))
