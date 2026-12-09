import os
import numpy as np
import pandas as pd
import pytest
from epw_climate_analyzer.chronological_lod import View,coordinates,full_view,supports_overlay
from epw_climate_analyzer.measured_science import Field
from epw_climate_analyzer.timeseries import OverlaySeries
from epw_climate_analyzer import universal_overlay as u

def series(n=411456,minutes=60):
    idx=pd.date_range("1980-01-01",periods=n,freq=f"{minutes}min",tz="UTC")
    y=np.sin(np.arange(n)*.037)
    y[::157]=np.nan
    y[173]=12345.
    y[179]=-12345.
    return pd.Series(y,index=idx)

def independently_check(v,view,x,y,r):
    source=v.loc[(v.index>=view.start)&(v.index<view.end)]
    lookup={pd.Timestamp(t):value for t,value in zip(x,y) if t is not None}
    assert r["source_rows"]==len(source)
    assert r["vertices"]==len(x)==len(y)
    assert r["finite_rows"]==int(source.notna().sum())
    for t,value in lookup.items():
        expected=source.loc[t]
        if pd.isna(expected):assert value is None
        else:assert value==expected
    if r["mode"]=="exact":
        assert list(lookup)==list(source.index)
    else:
        span=view.end.value-view.start.value
        step=(span+view.bins-1)//view.bins
        groups={}
        for t,value in source.items():
            if pd.notna(value):
                k=(t.value-view.start.value)//step
                g=groups.setdefault(k,[])
                g.append((t,value))
        for g in groups.values():
            for t,value in (g[0],g[-1],min(g,key=lambda p:p[1]),max(g,key=lambda p:p[1])):
                assert lookup[t]==value
        assert r["retained_rows"]<=4*view.bins
    assert len(x)<=8*view.bins
    # A finite connected edge must not cross an absent label or missing value.
    prev=None
    for t,value in zip(x,y):
        if t is None or value is None:prev=None;continue
        t=pd.Timestamp(t)
        if prev is not None:
            segment=source.loc[prev:t]
            assert segment.notna().all()
            assert (segment.index.to_series().diff().dropna()<=pd.Timedelta(hours=1)).all()
        prev=t

@pytest.mark.parametrize("bins",[400,800,1200])
def test_extrema_and_gaps(bins):
    v=series(30000).drop(series(30000).index[200:240])
    view=View(v.index[0],v.index[-1]+pd.Timedelta(hours=1),bins)
    x,y,r=coordinates(v,"hourly",view)
    independently_check(v,view,x,y,r)
    assert 12345. in y and -12345. in y

def test_exact_detail_and_missing():
    v=series(10000)
    v=v.drop(v.index[165:170])
    view=View(v.index[100],v.index[300],400)
    x,y,r=coordinates(v,"hourly",view)
    independently_check(v,view,x,y,r)
    assert r["mode"]=="exact" and None in x and None in y

def test_large_and_all_missing_detail():
    v=series()
    view=View(v.index[0],v.index[-1]+pd.Timedelta(hours=1),800)
    x,y,r=coordinates(v,"hourly",view)
    assert r["mode"]=="extrema" and r["source_rows"]==411456
    assert max(a for a in y if a is not None)==12345.
    v.iloc[:20000]=np.nan
    detail=View(v.index[0],v.index[10000],400)
    assert coordinates(v,"hourly",detail)[2]["retained_rows"]==0

def test_overlay_exact_export_and_rollback(monkeypatch):
    v=series(10000)
    f=Field("temperature","dry_bulb_temperature_c","°C","mean","hourly","native",v)
    specs=[OverlaySeries("T","native:t","°C","Native")]
    fields={"t":f}
    empty=pd.DataFrame(index=v.index[:0])
    monkeypatch.setenv("IGE_R247C_CHRONOLOGICAL_LOD","0")
    assert not supports_overlay(specs,fields,"Overlaid axes")
    _,tables=u.build(empty,specs,fields,"Overlaid axes")
    expected=u.export_table(tables)
    monkeypatch.setenv("IGE_R247C_CHRONOLOGICAL_LOD","1")
    assert supports_overlay(specs,fields,"Overlaid axes")
    assert not supports_overlay(specs,fields,"Multi-panel meteogram")
    full=full_view(specs,fields)
    fig,unused=u.build(empty,specs,fields,"Overlaid axes",viewport=full)
    assert not unused and fig.data[0].meta["r247c_lod"]["mode"]=="extrema"
    pd.testing.assert_frame_equal(u.exact_native_export(specs,fields),expected)
    detail=View(v.index[100],v.index[150],400)
    fig,_=u.build(empty,specs,fields,"Overlaid axes",viewport=detail)
    assert fig.data[0].meta["r247c_lod"]["mode"]=="exact"
    pd.testing.assert_frame_equal(u.exact_native_export(specs,fields),expected)
