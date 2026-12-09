"""R2.44D: loaded identity, no duplicate aliases, source-neutral controls."""
from types import SimpleNamespace
import numpy as np
import pandas as pd
import pytest
from epw_climate_analyzer import loaded_variables as lv,universal_overlay as u
from epw_climate_analyzer.measured_science import Field
from epw_climate_analyzer.i18n.locale import set_locale
from test_r243q_integrated import PRELUDE,source_function

def fixture(res="hourly",stat="mean",code="tl"):
    idx=pd.date_range("2025-01-01",periods=3,freq={"hourly":"h","daily":"D"}[res],tz="UTC")
    f=Field(code,"dry_bulb_temperature_c","°C",stat,res,"Published labels",
            pd.Series([1.,np.nan,3.],index=idx))
    frame=f.values.rename(f.quantity).to_frame()
    frame.attrs["canonical_native_interval_minutes"]=60
    return frame,f

def options(frame,fields):
    ds=SimpleNamespace(data=frame,climate_id="fixture")
    standard={"Dry-bulb temperature":("dry_bulb_temperature_c","°C")}
    refs=u.reference_specs(ds,fields,"en")
    return lv.overlay_choices(frame,standard,refs)

def test_exact_alias_and_native_first():
    frame,f=fixture()
    standard,aliases,ordered=options(frame,{"t":f})
    assert standard=={} and ordered==["native:t"]
    assert aliases["native:t"]==("Dry-bulb temperature",f.quantity,f.unit)
    assert lv.default_choices(ordered,{"native:t":None},["Dry-bulb temperature"])==ordered

@pytest.mark.parametrize("difference",["values","coordinates","cadence","multiple","native_only"])
def test_distinct_series_not_hidden(difference):
    from dataclasses import replace
    frame,f=fixture()
    fields={"t":f}
    if difference=="values":frame.iloc[0,0]=99.
    if difference=="coordinates":frame.index=frame.index+pd.Timedelta(hours=1)
    if difference=="cadence":frame.attrs["canonical_native_interval_minutes"]=10
    if difference=="multiple":fields["t2"]=replace(f,code="tl2",statistic="max")
    if difference=="native_only":fields["t"]=replace(f,native_only=True)
    standard,aliases,ordered=options(frame,fields)
    assert "Dry-bulb temperature" in standard and not aliases
    assert ordered[:len(fields)]==["native:"+k for k in fields] or set(ordered[:len(fields)])=={"native:"+k for k in fields}

@pytest.mark.parametrize("locale",["en","de","es","ru"])
def test_inventory_localized_and_metadata_only(locale):
    frame,f=fixture()
    ds=SimpleNamespace(data=frame,climate_id="fixture")
    refs=u.reference_specs(ds,{"t":f},locale)
    rows=lv.inventory_rows(ds,{},refs,locale,str)
    assert len(rows)==1 and rows[0][1]=="°C" and rows[0][-1]=="tl"
    assert all(isinstance(v,str) for v in rows[0])
    state={};set_locale(state,locale)
    assert len(lv.labels(state))==9

def test_real_overlay_mixed_defaults_alias_and_qualified_aggregation():
    from streamlit.testing.v1 import AppTest
    script=PRELUDE+"\n"+source_function("render_time_series_overlay")+"""
idx=pd.date_range("2024-01-01",periods=48,freq="h",tz="UTC")
df=pd.DataFrame({"dry_bulb_temperature_c":[10.]*48,"relative_humidity_pct":[50.]*48},index=idx)
df.attrs["canonical_native_interval_minutes"]=60
t=Field("tl","dry_bulb_temperature_c","°C","mean","hourly","Published labels",df.dry_bulb_temperature_c)
dataset=SimpleNamespace(data=df,climate_id="fixture")
render_time_series_overlay(df,reference_fields={"t":t},dataset=dataset)
"""
    app=AppTest.from_string(script,default_timeout=45).run()
    assert not app.exception and not app.error
    assert app.session_state["overlay_variable_0"]=="native:t"
    first=app.selectbox(key="overlay_variable_0__i18n_en")
    assert len(first.options)==2 and any(s.endswith(" · tl") for s in first.options)
    resolution=app.selectbox(key="overlay_resolution_0__i18n_en")
    assert not resolution.disabled and "Daily" in resolution.options
    export=app.session_state["_active_filtered_export_df"]
    assert "reference_label" in set(export.time_kind)
    resolution.set_value("Daily").run()
    assert not app.exception and not app.error
    assert set(app.session_state["_active_filtered_export_df"].time_kind)=={"physical_interval"}

@pytest.mark.parametrize("virtual",["0","1"])
def test_real_overlay_auto_panels_for_three_units(monkeypatch,virtual):
    from streamlit.testing.v1 import AppTest
    monkeypatch.setenv("IGE_R247D_METEOGRAM",virtual)
    # Execute both actual application functions. Only the terminal renderer
    # and export publication are instrumented; page selection/building is real.
    script=PRELUDE+"\n"+source_function("render_native_meteogram")+"\n"+source_function("render_time_series_overlay")+"""
st.session_state["test_panels"]=[]
st.session_state["test_shared_export"]=False
def render_plot(fig,text):
    apply_chart_presentation(fig,ChartPresentationSettings())
    apply_explorer_display(fig)
    st.session_state["test_traces"]=[list(t.y) for t in fig.data]
    m=(fig.layout.meta or {}).get("r247d_panel")
    if m is not None:st.session_state["test_panels"].append(dict(m))
    st.plotly_chart(fig,key="test_overlay_"+str(m["ordinal"] if m is not None else 0))
def render_chart_export_controls(fig,*,exact_payload=None,exact_only=False):
    assert exact_only and callable(exact_payload)
    import io
    from zipfile import ZipFile
    with ZipFile(io.BytesIO(exact_payload(True))) as z:
        table=pd.read_csv(z.open("filtered_native.csv"))
        st.session_state["test_export_codes"]=sorted(table.source_code.unique())
        st.session_state["test_export_rows"]=len(table)
    st.session_state["test_shared_export"]=True

idx=pd.date_range("2024-01-01",periods=3,freq="D",tz="UTC")
df=pd.DataFrame(index=pd.DatetimeIndex([],tz="UTC"))
fields={k:Field(k,q,unit,"mean","daily","Published labels",pd.Series([1.,2.,3.],index=idx))
        for k,q,unit in [("t","dry_bulb_temperature_c","°C"),("h","relative_humidity_pct","%"),("w","wind_speed_m_s","m/s")]}
dataset=SimpleNamespace(data=pd.DataFrame(index=idx),climate_id="fixture")
render_time_series_overlay(df,reference_fields=fields,dataset=dataset)
"""
    app=AppTest.from_string(script,default_timeout=45).run()
    assert not app.exception and not app.error
    app.slider(key="overlay_number_series").set_value(3).run()
    assert not app.exception and not app.error
    display=app.selectbox(key="overlay_display_mode__i18n_en")
    assert display.disabled and display.options==["Multi-panel meteogram"]
    if virtual=="0":
        assert len(app.session_state["test_traces"])==3
    else:
        panels=app.session_state["test_panels"]
        assert [p["ordinal"] for p in panels]==[1,2]
        assert all(p["mode"]=="exact" for p in panels)
        assert app.session_state["test_shared_export"]
        assert app.session_state["test_export_codes"]==["h","t","w"]
        assert app.session_state["test_export_rows"]==9
        next(w for w in app.selectbox if w.key.startswith("_r247d_page_")).set_value(2).run()
        assert not app.exception and not app.error
        assert [p["ordinal"] for p in app.session_state["test_panels"]]==[3]
        assert app.session_state["test_export_codes"]==["h","t","w"]
        assert app.session_state["test_export_rows"]==9
