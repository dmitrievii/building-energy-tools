"""R2.45C adaptive exact tiles and reversible regular date transport."""
from contextlib import nullcontext
import json
import numpy as np
import pandas as pd
import pytest
import plotly.graph_objects as go
import plotly.io as pio
from epw_climate_analyzer import longterm_heatmap_transport as k
from epw_climate_analyzer.heatmap_controls import local_heatmap_settings,COUNTERS,STORE,DEFAULT,save_preferences,get_preferences,_commit_field
from epw_climate_analyzer.heatmap_presentation import CONTOURS,TILES,apply_heatmap_presentation
from epw_climate_analyzer.exporting import figure_to_dataframe,figure_to_csv_bytes

def fixture(days=12):
    x=pd.date_range("2020-02-25",periods=days,freq="D").strftime("%Y-%m-%d").tolist()
    z=np.add.outer(np.arange(24.),np.arange(days))/7
    z[1,3]=np.nan
    f=go.Figure(go.Heatmap(x=x,y=list(range(24)),z=z,coloraxis="coloraxis",
        meta={"heatmap_semantics":"continuous","heatmap_quantity":"dry_bulb_temperature_c"}))
    f.update_layout(title="Temperature",xaxis=dict(type="date",title="Date"),yaxis_title="Hour of day",
        coloraxis=dict(colorscale="Viridis",cmin=-10,cmax=40,colorbar=dict(title="°C")))
    return f

@pytest.mark.parametrize("fail_enqueue",[False,True])
@pytest.mark.parametrize("existing_scaled_fields",[False,True])
def test_transport_exact_and_restored_even_on_exception(monkeypatch,fail_enqueue,existing_scaled_fields):
    monkeypatch.setattr(k,"MIN_CELLS",100)
    f=fixture()
    if existing_scaled_fields:
        f.data[0].update(xtype="array",x0="2019-01-01",dx=1234)
    f.data[0].meta={**f.data[0].meta,"nested":{"a":[1,2],"b":"canonical"}}
    before=pio.to_json(f)
    export=figure_to_dataframe(f)
    csv=figure_to_csv_bytes(f)
    # Repeated publication must not accumulate metadata or alter report
    # snapshot identity, on either the normal or exceptional path.
    for _ in range(2):
        with (pytest.raises(RuntimeError,match="enqueue failure") if fail_enqueue else nullcontext()):
            with k.compact_transport(f) as receipt:
                t=f.data[0]
                assert receipt["columns"]==12 and receipt["cells"]==288
                assert len(t.x)==0 and t.x0=="2020-02-25" and t.dx==86400000 and t.xtype=="scaled"
                assert t.meta["r245c_regular_calendar"]==receipt
                reconstructed=pd.date_range(t.x0,periods=12,freq="D").strftime("%Y-%m-%d")
                assert reconstructed[-1]==receipt["last"]
                np.testing.assert_array_equal(t.z,fixture().data[0].z)
                # The actual publication retains an empty x key, not the
                # complete calendar. z is unmodified.
                published=json.loads(pio.to_json(f))
                assert published["data"][0]["x"]==[]
                if fail_enqueue:raise RuntimeError("enqueue failure")
        restored=pio.to_json(f)
        assert json.loads(restored)==json.loads(before)
        assert restored==before
        assert "r245c_regular_calendar" not in f.data[0].meta
        pd.testing.assert_frame_equal(figure_to_dataframe(f),export)
        assert figure_to_csv_bytes(f)==csv

@pytest.mark.parametrize("kind",["small","irregular","categorical","contour","year","rangebreak","transpose"])
def test_unqualified_charts_keep_original(kind,monkeypatch):
    if kind!="small":monkeypatch.setattr(k,"MIN_CELLS",100)
    f=fixture()
    if kind=="irregular":f.data[0].x=list(f.data[0].x[:-1])+["2020-03-20"]
    if kind=="categorical":f.data[0].meta={"heatmap_semantics":"categorical"}
    if kind=="contour":apply_heatmap_presentation(f,CONTOURS)
    if kind=="year":f.update_yaxes(title="Year")
    if kind=="rangebreak":f.update_xaxes(rangebreaks=[dict(bounds=["sat","mon"])])
    if kind=="transpose":f.data[0].transpose=True
    before=pio.to_json(f)
    with k.compact_transport(f) as receipt:assert receipt is None
    assert pio.to_json(f)==before

def test_adaptive_default_and_explicit_choice_across_reruns():
    from streamlit.testing.v1 import AppTest
    source="""
import streamlit as st
import pandas as pd,numpy as np
import plotly.graph_objects as go
from epw_climate_analyzer import longterm_heatmap_transport as k
from epw_climate_analyzer.heatmap_controls import local_heatmap_settings,COUNTERS
from unittest.mock import patch
large=st.checkbox('Large',value=True)
n=12 if large else 3
f=go.Figure(go.Heatmap(x=pd.date_range('2020-01-01',periods=n,freq='D').strftime('%Y-%m-%d').tolist(),
 y=list(range(24)),z=np.add.outer(np.arange(24.),np.arange(n)),coloraxis='coloraxis',
 meta={'heatmap_semantics':'continuous','heatmap_quantity':'dry_bulb_temperature_c'}))
f.update_layout(title='Temperature',xaxis=dict(type='date',title='Date'),yaxis_title='Hour of day',
 coloraxis=dict(colorscale='Viridis',cmin=-10,cmax=40,colorbar=dict(title='°C')))
st.session_state[COUNTERS]={}
with patch.object(k,'MIN_CELLS',100):
    st.session_state['chosen']=local_heatmap_settings(st,f)['mode']
"""
    at=AppTest.from_string(source).run(timeout=30)
    assert not list(at.exception) and at.session_state["chosen"]==TILES
    at.checkbox[0].uncheck().run(timeout=30)
    assert not list(at.exception) and at.session_state["chosen"]==CONTOURS
    at.checkbox[0].check().run(timeout=30)
    assert not list(at.exception) and at.session_state["chosen"]==TILES
    radio=next(r for r in at.radio if r.label=="Heat-map visualization")
    radio.set_value(CONTOURS).run(timeout=30)
    assert not list(at.exception) and at.session_state["chosen"]==CONTOURS
    at.run(timeout=30)
    assert at.session_state["chosen"]==CONTOURS

def test_legacy_saved_mode_retained():
    state={}
    save_preferences(state,"legacy",{**DEFAULT,"mode":CONTOURS})
    assert "_mode_explicit" not in get_preferences(state,"legacy")
    assert get_preferences(state,"legacy")["mode"]==CONTOURS
