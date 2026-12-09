"""Independent calendar geometry, matrix, color and capture authority."""
import json
import numpy as np
import pandas as pd
import pytest
import plotly.graph_objects as go
import plotly.io as pio
from epw_climate_analyzer import progressive_heatmap as k,heatmap_presentation as hp
from epw_climate_analyzer.heatmap_controls import DEFAULT
from epw_climate_analyzer.exporting import figure_to_csv_bytes
from epw_climate_analyzer.longterm_heatmap_transport import compact_transport

def fixture(days=4383,shared=True):
    dates=pd.date_range("1999-02-13",periods=days,freq="D")
    x=dates.strftime("%Y-%m-%d").tolist()
    z=10*np.sin(np.arange(days)/59.)[None,:]+np.arange(24.)[:,None]
    z[0,::5]=np.nan
    z[1,(dates.year==2000)&(dates.month==2)]=np.nan
    args=dict(coloraxis="coloraxis") if shared else dict(zmin=-20,zmax=40,colorscale="Viridis",colorbar=dict(title="°C"))
    f=go.Figure(go.Heatmap(x=x,y=list(range(24)),z=z,**args,
        meta={"heatmap_semantics":"continuous","heatmap_quantity":"dry_bulb_temperature_c"}))
    f.update_layout(title="Temperature",xaxis=dict(type="date",title="Date"),yaxis_title="Hour of day")
    if shared:f.update_layout(coloraxis=dict(colorscale="Viridis",cmin=-20,cmax=40,colorbar=dict(title="°C")))
    return f

@pytest.mark.parametrize("shared",[True,False])
def test_exact_calendar_month_edges_and_independent_means(monkeypatch,shared):
    monkeypatch.setenv("IGE_R247E_PROGRESSIVE_HEATMAP","1")
    f=fixture(shared=shared);t=f.data[0]
    assert k.candidate(f) is t
    raw=np.array(t.z,copy=True);dates=pd.DatetimeIndex(t.x)
    view=k.View("monthly",str(t.x[0]),str(t.x[-1]))
    item=k.select(t,view)
    # Independent pandas calendar grouping, no reuse of production bins.
    frame=pd.DataFrame(raw.T,index=dates)
    groups=frame.groupby(dates.to_period("M"))
    np.testing.assert_allclose(item["z"],groups.mean().to_numpy().T,rtol=1e-14,atol=1e-14,equal_nan=True)
    np.testing.assert_array_equal(item["counts"],groups.count().to_numpy().T)
    edges=pd.DatetimeIndex(item["x"])
    assert edges[0]==dates[0]-pd.Timedelta(hours=12)
    assert edges[-1]==dates[-1]+pd.Timedelta(hours=12)
    assert edges[1]==pd.Timestamp("1999-03-01")-pd.Timedelta(hours=12)
    feb=item["labels"].index("2000-02")
    assert edges[feb+1]-edges[feb]==pd.Timedelta(days=29)
    assert item["counts"][1,feb]==0 and np.isnan(item["z"][1,feb])
    hp.apply_heatmap_presentation(f,hp.TILES,dynamic_legend=True)
    before=pio.to_json(f);export=figure_to_csv_bytes(f)
    displayed=k.display_figure(f,view,DEFAULT|{"mode":hp.TILES})
    assert displayed is not f and len(displayed.data[0].x)==item["z"].shape[1]+1
    np.testing.assert_array_equal(displayed.data[0].z,item["z"])
    np.testing.assert_array_equal(np.asarray(displayed.data[0].customdata)[:,:,1].astype(int),item["counts"])
    meta=displayed.layout.meta["r247e_progressive"]
    assert meta["aggregation"]=="available_daily_cell_mean" and meta["global_zmin"]==-20 and meta["global_zmax"]==40
    assert meta["source_shape"]==list(raw.shape)
    assert pio.to_json(f)==before and figure_to_csv_bytes(f)==export
    assert "r247e_progressive" not in (f.layout.meta or {})

@pytest.mark.parametrize("mode",[hp.TILES,hp.CONTOURS,hp.HYBRID])
def test_exact_viewport_contours_and_source_unchanged(monkeypatch,mode):
    monkeypatch.setenv("IGE_R247E_PROGRESSIVE_HEATMAP","1")
    f=fixture();t=f.data[0]
    hp.apply_heatmap_presentation(f,hp.TILES,dynamic_legend=True)
    before=pio.to_json(f);export=figure_to_csv_bytes(f)
    view=k.View("daily","2000-01-01","2000-12-31")
    local=DEFAULT|{"mode":mode}
    out=k.display_figure(f,view,local)
    expected=np.asarray(t.z)[:,pd.DatetimeIndex(t.x).year==2000]
    np.testing.assert_array_equal(out.data[0].z,expected)
    assert len(out.data[0].x)==366 and out.data[0].x[59]=="2000-02-29"
    contours=[x for x in out.data if x.type=="contour"]
    assert len(contours)==int(mode!=hp.TILES)
    if contours:
        c=contours[0]
        np.testing.assert_array_equal(c.z,expected)
        assert tuple(c.x)==tuple(out.data[0].x) and tuple(c.y)==tuple(out.data[0].y)
        assert c.connectgaps is False and c.line.smoothing==0
        assert c.meta["presentation_only_trace"] is True
    assert out.layout.coloraxis.cmin==-20 and out.layout.coloraxis.cmax==40
    assert out.layout.xaxis.range[0]=="1999-12-31T12:00:00"
    assert out.layout.xaxis.range[-1]=="2000-12-31T12:00:00"
    assert out.layout.meta["r247e_progressive"]["matrix_sha256"]==k.matrix_digest(expected)
    assert pio.to_json(f)==before and figure_to_csv_bytes(f)==export
    assert k.display_figure(f,k.View("full",t.x[0],t.x[-1]),local) is f
    with compact_transport(f) as receipt:assert receipt["cells"]==24*4383
    assert pio.to_json(f)==before

@pytest.mark.parametrize("defect",["disabled","irregular","categorical","customdata","shape","rangebreak","no_domain"])
def test_unqualified_route_unchanged(monkeypatch,defect):
    monkeypatch.setenv("IGE_R247E_PROGRESSIVE_HEATMAP","0" if defect=="disabled" else "1")
    f=fixture();t=f.data[0]
    if defect=="irregular":t.x=list(t.x[:-1])+["2099-12-31"]
    if defect=="categorical":t.meta={"heatmap_semantics":"categorical"}
    if defect=="customdata":t.customdata=np.zeros(np.shape(t.z))
    if defect=="shape":f.add_shape(type="line",x0=t.x[0],x1=t.x[-1],y0=0,y1=1)
    if defect=="rangebreak":f.update_xaxes(rangebreaks=[dict(bounds=["sat","mon"])])
    if defect=="no_domain":f.layout.coloraxis.cmin=None
    before=pio.to_json(f)
    assert k.candidate(f) is None
    assert pio.to_json(f)==before

def test_bounded_daily_view():
    with pytest.raises(ValueError):k.View("daily","2000-01-01","2006-01-01")
    k.View("daily","2000-01-01","2004-12-31")
