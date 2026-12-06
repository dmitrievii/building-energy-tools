"""Integrated R2.43Q qualification of real shared controls and locale changes."""
from pathlib import Path
from types import SimpleNamespace
import ast
import pandas as pd
import pytest
from epw_climate_analyzer import universal_overlay as u
from epw_climate_analyzer.measured_science import Field
from epw_climate_analyzer.i18n import tr
from epw_climate_analyzer.i18n.public_surface import message
from epw_climate_analyzer.i18n.locale import set_locale,SUPPORTED_LOCALES
from epw_climate_analyzer.native_calendar_ui import label as calendar_label

RES=("10min","hourly","daily","monthly","annual")
ALIASES=("t","h","d","m","y")
FREQ=("10min","h","D","MS","YS")

@pytest.mark.parametrize("res,alias,freq",zip(RES,ALIASES,FREQ))
def test_reference_resolution_binding_and_conflict(res,alias,freq):
    idx=pd.date_range("2020-01-01",periods=3,freq=freq,tz="UTC")
    f=Field("temperature","dry_bulb_temperature_c","°C","mean",res,"source label",pd.Series([1.,2.,3.],index=idx))
    raw=pd.DataFrame({"temperature":f.values})
    dataset=SimpleNamespace(data=raw)
    for declared in (alias,res,None):
        raw.attrs["canonical_native_resolution"]=declared
        actual=u.reference_resolution(dataset,{"t":f})
        assert actual==res
        anchor=u.filter_anchor(raw.iloc[:,0:0],{"t":f},{},actual)
        assert anchor.attrs["r237_reference_resolution"]==res
        assert anchor.index.equals(idx)
    raw.attrs["canonical_native_resolution"]="annual" if res!="annual" else "daily"
    with pytest.raises(ValueError,match="cadence differs"):u.reference_resolution(dataset,{"t":f})

def source_function(name):
    source=(Path(__file__).resolve().parents[1]/"app.py").read_text(encoding="utf-8")
    fn=next(n for n in ast.parse(source).body if isinstance(n,ast.FunctionDef) and n.name==name)
    return ast.get_source_segment(source,fn)

PRELUDE="""
import pandas as pd
import streamlit as st
from types import SimpleNamespace
from epw_climate_analyzer.measured_science import Field
from epw_climate_analyzer import universal_overlay as u,sidebar_layout as _sidebar_layout
from epw_climate_analyzer.timeseries import OverlaySeries,native_resolution_minutes,available_resolution_labels,build_overlay_figure,validate_unit_families
from epw_climate_analyzer.chart_theme import metric_color
from epw_climate_analyzer.i18n.explorer import apply_explorer_display
from epw_climate_analyzer.chart_presentation import apply_chart_presentation,ChartPresentationSettings
from epw_climate_analyzer.temporal_filtering import available_years,filter_year,filter_datetime_range,with_time_basis,CHRONOLOGICAL,CALENDAR_PROFILE,INTERANNUAL_OVERLAY
from epw_climate_analyzer.aggregations import filter_by_months_and_hours
from calendar import month_abbr
MONTHS={month_abbr[i]:i for i in range(1,13)}
VARIABLES={"Dry-bulb temperature":("dry_bulb_temperature_c","°C"),"Relative humidity":("relative_humidity_pct","%")}
def render_plot(fig,text):
    apply_chart_presentation(fig,ChartPresentationSettings())
    apply_explorer_display(fig)
    st.session_state["test_title"]=str(fig.layout.title.text)
    st.session_state["test_traces"]=[list(t.y) for t in fig.data]
    st.session_state["test_meta"]=dict(fig.layout.meta or {})
    st.plotly_chart(fig,key="test_overlay")
"""

@pytest.mark.parametrize("res,alias,freq",zip(RES,ALIASES,FREQ))
def test_real_shared_overlay_controls_locale_switch_and_reference_filter(res,alias,freq):
    from streamlit.testing.v1 import AppTest
    script=PRELUDE+"\n"+source_function("sidebar_filters")+"\n"+source_function("render_time_series_overlay")+f"""
res={res!r}
idx=pd.date_range("2024-01-01",periods=4,freq={freq!r},tz="UTC")
t=Field("temperature","dry_bulb_temperature_c","°C","mean",res,"Published labels",pd.Series([1.,2.,3.,4.],index=idx))
h=Field("humidity","relative_humidity_pct","%","mean",res,"Published labels",pd.Series([50.,60.,70.,80.],index=idx))
fields={{"t":t,"h":h}}
dataset=SimpleNamespace(data=pd.DataFrame(index=idx),climate_id="fixture")
dataset.data.attrs["canonical_native_resolution"]={alias!r}
empty=pd.DataFrame(index=pd.DatetimeIndex([],tz="UTC"))
anchor=u.filter_anchor(empty,fields,VARIABLES,u.reference_resolution(dataset,fields))
st.session_state.setdefault("global_data_range_mode","Custom")
selected=sidebar_filters(anchor)
empty,fields=u.restrict(empty,fields,selected.index)
render_time_series_overlay(empty,reference_fields=fields,dataset=dataset)
"""
    app=AppTest.from_string(script,default_timeout=45)
    for locale in SUPPORTED_LOCALES:
        app.session_state["_ige_i18n_locale"]=locale
        app.run()
        assert not app.exception and not app.error
        state={};set_locale(state,locale)
        for key,label in (("p4_overlay_analysis","analysis"),("overlay_display_mode","display_mode")):
            controls=[w for w in app.selectbox if w.key==key+"__i18n_"+locale]
            assert len(controls)==1 and controls[0].label==message(state,label)
        for i in range(2):
            controls=[w for w in app.selectbox if w.key==f"overlay_resolution_{i}__i18n_{locale}"]
            assert len(controls)==1 and controls[0].disabled
            assert controls[0].options==[calendar_label(state,res)]
            assert app.session_state[f"overlay_resolution_{i}"]=="Native"
        assert not any(w.key.startswith("overlay_start_") for w in app.date_input)
        hours=[w for w in app.slider if w.key=="global_hours_hourly_source"]
        months=[w for w in app.multiselect if w.key.startswith("global_months_hourly_source")]
        assert bool(hours)==(res in ("10min","hourly"))
        assert bool(months)==(res!="annual")
        assert len(app.time_input)==(2 if res in ("10min","hourly") else 0)
        assert len(app.date_input)==2
        assert app.session_state["test_meta"]["ige_overlay_contract"]=="R243C-reference-overlay-v1"
        assert len(app.session_state["_active_filtered_export_df"])==8
        assert app.session_state["test_title"].replace("<b>","").replace("</b>","")==tr("public.overlay_title",locale=locale)
        assert {tuple(t) for t in app.session_state["test_traces"]}=={(1.,2.,3.,4.),(50.,60.,70.,80.)}

def test_epw_physical_overlay_uses_same_public_controls_and_localized_title():
    from streamlit.testing.v1 import AppTest
    script=PRELUDE+"\n"+source_function("render_time_series_overlay")+"""
idx=pd.date_range("2024-01-01",periods=48,freq="h")
df=pd.DataFrame({"dry_bulb_temperature_c":[10.]*48,"relative_humidity_pct":[50.]*48},index=idx)
df.attrs["canonical_native_interval_minutes"]=60
render_time_series_overlay(df)
"""
    app=AppTest.from_string(script,default_timeout=45)
    for locale in SUPPORTED_LOCALES:
        app.session_state["_ige_i18n_locale"]=locale
        app.run()
        assert not app.exception and not app.error
        state={};set_locale(state,locale)
        for key,label in (("p4_overlay_analysis","analysis"),("overlay_display_mode","display_mode")):
            control=next(w for w in app.selectbox if w.key==key+"__i18n_"+locale)
            assert control.label==message(state,label) and not control.disabled
        for i in range(2):
            control=next(w for w in app.selectbox if w.key==f"overlay_resolution_{i}__i18n_{locale}")
            assert not control.disabled and len(control.options)>1
        assert len(app.session_state["_active_filtered_export_df"])==48
        assert app.session_state["test_title"].replace("<b>","").replace("</b>","")==tr("public.overlay_title",locale=locale)
