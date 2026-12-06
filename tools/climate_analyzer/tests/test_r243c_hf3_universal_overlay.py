from types import SimpleNamespace
from pathlib import Path
import ast
import numpy as np
import pandas as pd
import pytest
from epw_climate_analyzer.measured_science import Field
from epw_climate_analyzer import universal_overlay as u
from epw_climate_analyzer.timeseries import OverlaySeries, aggregate_series, available_resolution_labels, build_overlay_figure

def field(code, quantity, unit, res, dates, values, stat="provider_reference_value"):
    return Field(code,quantity,unit,stat,res,"Published labels",
                 pd.Series(values,index=pd.to_datetime(dates,utc=True)))

def spec(key, f, resolution="Native"):
    return OverlaySeries(f.code,"native:"+key,f.unit,resolution)

def empty():
    return pd.DataFrame(index=pd.DatetimeIndex([],tz="UTC"))

@pytest.mark.parametrize("res,dates",[
 ("10min",["2025-01-01 00:00","2025-01-01 00:10","2025-01-01 00:30"]),
 ("hourly",["2025-01-01 00:00","2025-01-01 01:00","2025-01-01 03:00"]),
 ("daily",["2025-01-01","2025-01-02","2025-01-04"]),
 ("monthly",["2025-01-01","2025-02-01","2025-04-01"]),
 ("annual",["2023-01-01","2024-01-01","2026-01-01"]),
])
def test_native_exact_labels_no_gap_connection_or_upsampling(res,dates):
    f=field("temperature","dry_bulb_temperature_c","°C",res,dates,[1.,2.,3.])
    fig,tables=u.build(empty(),[spec("a",f)],{"a":f},"Overlaid axes")
    assert list(tables[0].timestamp)==list(f.values.index)
    assert list(tables[0].value)==[1.,2.,3.]
    assert list(fig.data[0].y)==[1.,2.,None,3.]
    assert not fig.data[0].connectgaps
    assert "interval_end" not in tables[0]
    assert set(tables[0].time_kind)=={"reference_label"}
    assert set(tables[0].resolution)=={res}
    with pytest.raises(ValueError,match="do not admit"):
        u.build(empty(),[spec("a",f,"1 h")],{"a":f},"Overlaid axes")

def test_mixed_union_independent_envelope_and_export():
    index=pd.date_range("2025-01-02",periods=3,freq="h",tz="UTC")
    df=pd.DataFrame({"dry_bulb_temperature_c":[2.,3.,4.]},index=index)
    df.attrs["canonical_native_interval_minutes"]=60
    f=field("RR","total_precipitation_depth_mm","mm","daily",
        ["2024-12-30","2024-12-31","2025-01-01","2025-01-03","2025-01-04"],[np.nan,1.,np.nan,2.,np.nan],"sum")
    variables={"Dry-bulb temperature":("dry_bulb_temperature_c","°C")}
    anchor=u.filter_anchor(df,{"rain":f},variables,"daily")
    assert anchor.index.min()==pd.Timestamp("2024-12-31",tz="UTC")
    assert anchor.index.max()==pd.Timestamp("2025-01-03",tz="UTC")
    physical,fields=u.restrict(df,{"rain":f},anchor.index)
    assert len(physical)==3
    assert len(fields["rain"].values)==3
    fig,tables=u.build(physical,[OverlaySeries("Temperature","dry_bulb_temperature_c","°C","Native"),spec("rain",fields["rain"])],fields,"Overlaid axes")
    assert [t.yaxis for t in fig.data]==["y","y2"]
    assert pd.Timestamp(fig.layout.xaxis.range[0])==pd.Timestamp("2024-12-31",tz="UTC")
    export=u.export_table(tables)
    assert set(export.time_kind)=={"physical_interval","reference_label"}
    native=export.loc[export.time_kind=="reference_label"]
    assert native.interval_end.isna().all()
    assert native.value.isna().sum()==1
    assert set(native.source_code)=={"RR"}
    assert set(native.aggregation)=={"sum"}
    assert df.equals(pd.DataFrame({"dry_bulb_temperature_c":[2.,3.,4.]},index=index))

def test_exact_units_and_categorical_panels():
    dates=["2025-01-01","2025-01-02"]
    a=field("P","pressure","Pa","daily",dates,[101000.,102000.])
    b=field("P2","pressure","hPa","daily",dates,[1010.,1020.])
    c=field("RSKF","form","code","daily",dates,["0","3"],"category")
    fields={"a":a,"b":b,"c":c}
    fig,_=u.build(empty(),[spec("a",a),spec("b",b)],fields,"Overlaid axes")
    assert fig.layout.yaxis.title.text=="Pa"
    assert fig.layout.yaxis2.title.text=="hPa"
    with pytest.raises(u.CategoricalAxesError):
        u.build(empty(),[spec("a",a),spec("c",c)],fields,"Overlaid axes")
    fig,tables=u.build(empty(),[spec("a",a),spec("c",c)],fields,"Multi-panel meteogram")
    assert fig.layout.yaxis2.type=="category"
    assert list(tables[1].value)==["0","3"]

def test_declared_resolution_overrides_sparse_index_and_physical_gaps():
    idx=pd.to_datetime(["2025-01-01 00:00","2025-01-01 03:00","2025-01-01 04:00"])
    df=pd.DataFrame({"dry_bulb_temperature_c":[1.,np.nan,4.]},index=idx)
    df.attrs["canonical_native_interval_minutes"]=60
    with pytest.raises(ValueError,match="Cannot upsample"):
        aggregate_series(df,"dry_bulb_temperature_c","30 min",idx[0],idx[-1]+pd.Timedelta(hours=1))
    fig,_=build_overlay_figure(df,[OverlaySeries("T","dry_bulb_temperature_c","°C","Native")],idx[0],idx[-1]+pd.Timedelta(hours=1))
    assert list(fig.data[0].y)==[1.,None,None,4.]
    for resolution,forbidden in [("daily","1 h"),("monthly","Daily"),("annual","Monthly")]:
        df.attrs["canonical_native_resolution"]=resolution
        assert forbidden not in available_resolution_labels(df)

def test_canonical_app_dispatch_routes_and_native_lock():
    root=Path(__file__).resolve().parents[1]
    app=(root/"app.py").read_text(encoding="utf-8")
    tree=ast.parse(app)
    fn=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=="render_time_series_overlay")
    source=ast.get_source_segment(app,fn)
    assert 'admitted=["Native"] if reference is not None else resolutions' in source
    assert 'universal.export_table(tables)' in source
    assert 'render_plot(overlay_display(fig,st.session_state)' in source
    assert 'render_reference_overlay=_r243_render_reference_overlay' in app
    assert 'if page=="Time Series and Overlay" and overlay is not None' in (root/"epw_climate_analyzer/native_calendar_ui.py").read_text()
    assert 'if page=="Time Series and Overlay" and render_reference_overlay is not None' in (root/"epw_climate_analyzer/meteoswiss_ui.py").read_text()

def test_shared_streamlit_controls_for_native_fields():
    from streamlit.testing.v1 import AppTest
    root=Path(__file__).resolve().parents[1]
    source=(root/"app.py").read_text(encoding="utf-8")
    fn=next(n for n in ast.parse(source).body if isinstance(n,ast.FunctionDef) and n.name=="render_time_series_overlay")
    script="""
import pandas as pd
import streamlit as st
from types import SimpleNamespace
from epw_climate_analyzer.measured_science import Field
from epw_climate_analyzer.timeseries import OverlaySeries,native_resolution_minutes,available_resolution_labels
from epw_climate_analyzer.chart_theme import metric_color
VARIABLES={"Dry-bulb temperature":("dry_bulb_temperature_c","°C")}
index=pd.date_range("2025-01-01",periods=3,freq="MS",tz="UTC")
df=pd.DataFrame(index=pd.DatetimeIndex([],tz="UTC"))
f=Field("temperature","dry_bulb_temperature_c","°C","mean","monthly","Published labels",pd.Series([1.,2.,3.],index=index))
dataset=SimpleNamespace(data=pd.DataFrame(index=index),climate_id="fixture")
def render_plot(fig,text):
    st.session_state["test_values"]=list(fig.data[0].y)
    st.plotly_chart(fig,key="test_overlay")
"""
    app=AppTest.from_string(script+"\n"+ast.get_source_segment(source,fn)+"\nrender_time_series_overlay(df,reference_fields={'t':f},dataset=dataset)",default_timeout=45).run()
    assert not app.exception
    menus=[w for w in app.selectbox if w.key.startswith("p4_overlay_analysis__")]
    assert len(menus)==1 and menus[0].options==["Time series overlay"] and menus[0].disabled
    res=next(w for w in app.selectbox if w.key.startswith("overlay_resolution_0__"))
    assert res.disabled and res.options==["Monthly"]
    assert app.session_state["overlay_resolution_0"]=="Native"
    assert len(app.date_input)==0 and len(app.time_input)==0
    assert app.session_state["test_values"]==[1.,2.,3.]
    assert len(app.session_state["_active_filtered_export_df"])==3


@pytest.mark.parametrize("locale,labels",[
    ("en",("10 min","Hourly","Daily","Monthly","Annual")),
    ("de",("10 min","Stündlich","Täglich","Monatlich","Jährlich")),
    ("es",("10 min","Horario","Diario","Mensual","Anual")),
    ("ru",("10 мин","Часовые","Суточные","Месячные","Годовые")),
])
@pytest.mark.parametrize("resolution",["10min","hourly","daily","monthly","annual"])
def test_reference_resolution_uses_exact_canonical_cadence(locale,labels,resolution):
    from epw_climate_analyzer.i18n.locale import set_locale
    state={}
    set_locale(state,locale)
    f=field("temperature","dry_bulb_temperature_c","°C",resolution,["2025-01-01"],[1.])
    reference=("Temperature","native:t","°C",f)
    expected=labels[("10min","hourly","daily","monthly","annual").index(resolution)]
    assert u.resolution_label("Native",reference,state,lambda v:"legacy "+v)==expected
    assert u.resolution_label("Native",None,state,lambda v:"legacy "+v)=="legacy Native"


def test_overlay_figure_identity_independent_of_title_and_bound_to_trace():
    f=field("temperature","dry_bulb_temperature_c","°C","annual",
            ["2023-01-01","2024-01-01","2025-01-01"],[1.,2.,3.],"mean")
    for mode in ("Overlaid axes","Multi-panel meteogram"):
        fig,tables=u.build(empty(),[spec("a",f)],{"a":f},mode)
        assert fig.layout.meta["ige_overlay_contract"]=="R243C-reference-overlay-v1"
        assert fig.layout.meta["display"]==mode
        assert fig.data[0].meta=={"ige_time_kind":"reference_label","source_code":"temperature",
            "variable":"dry_bulb_temperature_c","unit":"°C","resolution":"annual","aggregation":"mean"}
        fig.update_layout(title="<b>"+fig.layout.title.text+"</b>")
        from epw_climate_analyzer.figure_interpretation_contract import bind_figure_interpretation
        bind_figure_interpretation(fig,"Native observations")
        assert fig.layout.meta["ige_overlay_contract"]=="R243C-reference-overlay-v1"
        assert fig.data[0].meta["source_code"]=="temperature"
        assert list(fig.data[0].y)==list(tables[0].value)==[1.,2.,3.]
