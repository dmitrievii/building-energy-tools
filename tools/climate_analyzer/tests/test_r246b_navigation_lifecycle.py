"""R2.46B: routing authority and local navigation tree admission."""
import pytest
from epw_climate_analyzer import sidebar_layout as nav
from epw_climate_analyzer.ui_contract import NAVIGATION_KEY,NAVIGATION_PAGES

def test_route_escalation_is_only_for_admitted_transition_or_service_exit():
    state={NAVIGATION_KEY:"Temperature","_r219_available_pages":("Temperature","Overview")}
    assert not nav.navigation_requires_full_run(state,"Temperature")
    assert nav.navigation_requires_full_run(state,"Overview")
    assert not nav.navigation_requires_full_run(state,"Compare Climates")
    state[nav.SERVICE_KEY]=True
    assert nav.navigation_requires_full_run(state,"Temperature")
    assert not nav.navigation_requires_full_run(state,"Compare Climates")

@pytest.mark.parametrize("enabled",[True,False])
def test_actual_native_tree_preserves_route_and_expansion(monkeypatch,enabled):
    monkeypatch.setenv("IGE_R246B_NAVIGATION_FRAGMENT","1" if enabled else "0")
    from streamlit.testing.v1 import AppTest
    app=AppTest.from_string("""
import streamlit as st
from epw_climate_analyzer.sidebar_layout import render_navigation
from epw_climate_analyzer.ui_contract import NAVIGATION_PAGES
st.write(render_navigation(st,NAVIGATION_PAGES))
""").run(timeout=30)
    assert not list(app.exception)
    app.sidebar.button(key="_r219_group_Climate").click().run(timeout=30)
    assert not list(app.exception)
    assert app.session_state[nav.OPEN_GROUPS]==("Climate",)
    app.sidebar.button(key=nav.page_button_key("Temperature")).click().run(timeout=30)
    assert not list(app.exception)
    assert app.session_state[NAVIGATION_KEY]=="Temperature"
    app.sidebar.button(key="_r219_group_Climate").click().run(timeout=30)
    assert not list(app.exception)
    assert app.session_state[NAVIGATION_KEY]=="Temperature"
    assert app.session_state[nav.OPEN_GROUPS]==()
    app.sidebar.button(key="_r219_group_Climate").click().run(timeout=30)
    assert not list(app.exception)
    assert app.session_state[nav.OPEN_GROUPS]==("Climate",)
    app.sidebar.button(key=nav.page_button_key("Temperature")).click().run(timeout=30)
    assert not list(app.exception)
    assert app.session_state[NAVIGATION_KEY]=="Temperature"
    app.sidebar.button(key="_r219_nav_Overview_button").click().run(timeout=30)
    assert not list(app.exception)
    assert app.session_state[NAVIGATION_KEY]=="Overview"

def test_fallback_requires_real_fragment_and_respects_rollback(monkeypatch):
    from types import SimpleNamespace
    monkeypatch.delenv("IGE_R246B_NAVIGATION_FRAGMENT",raising=False)
    assert not nav.navigation_fragment_enabled(SimpleNamespace())
    assert not nav.navigation_fragment_enabled(SimpleNamespace(fragment=lambda f:f))
    monkeypatch.setenv("IGE_R246B_NAVIGATION_FRAGMENT","1")
    assert nav.navigation_fragment_enabled(SimpleNamespace(fragment=lambda f:f))
    monkeypatch.setenv("IGE_R246B_NAVIGATION_FRAGMENT","0")
    assert not nav.navigation_fragment_enabled(SimpleNamespace(fragment=lambda f:f))

@pytest.mark.parametrize("configured",[None,"2"])
def test_client_navigation_direct_authority_and_untracked_expanders(monkeypatch,configured):
    if configured is None:
        monkeypatch.delenv("IGE_R246B_NAVIGATION_FRAGMENT",raising=False)
    else:
        monkeypatch.setenv("IGE_R246B_NAVIGATION_FRAGMENT",configured)
    from streamlit.testing.v1 import AppTest
    app=AppTest.from_string("""
import streamlit as st
from epw_climate_analyzer.sidebar_layout import render_navigation,navigation_mode
from epw_climate_analyzer.ui_contract import NAVIGATION_PAGES
st.session_state["actual_mode"]=navigation_mode(st)
st.write(render_navigation(st,NAVIGATION_PAGES))
""").run(timeout=30)
    assert not list(app.exception)
    assert app.session_state["actual_mode"]=="client"
    assert app.session_state[NAVIGATION_KEY]=="Overview"
    # All admitted routes are mounted even in browser-collapsed groups.
    assert app.sidebar.button(key=nav.page_button_key("Temperature"))
    app.sidebar.button(key=nav.page_button_key("Temperature")).click().run(timeout=30)
    assert not list(app.exception)
    assert app.session_state[NAVIGATION_KEY]=="Temperature"
    app.sidebar.button(key="_r219_nav_Overview_button").click().run(timeout=30)
    assert not list(app.exception)
    assert app.session_state[NAVIGATION_KEY]=="Overview"

def test_direct_route_rejects_stale_nonadmitted_page():
    state={NAVIGATION_KEY:"Temperature","_r219_available_pages":("Temperature","Overview")}
    nav._direct_route(state,"Compare Climates")
    assert state[NAVIGATION_KEY]=="Temperature"
    nav._direct_route(state,"Overview")
    assert state[NAVIGATION_KEY]=="Overview"


def test_hf3_daily_amplitude_matches_original_for_gaps_and_missing_values():
    import numpy as np
    import pandas as pd
    from epw_climate_analyzer.statistics import _daily_temperature_amplitude
    index=pd.date_range("2020-02-26",periods=24*8,freq="h")
    values=np.sin(np.arange(len(index)))*19.5
    values[24:48]=np.nan
    frame=pd.DataFrame({"dry_bulb_temperature_c":values},index=index).drop(index[72:96])
    for subset in (frame,frame.iloc[3:75],frame.iloc[:0],frame.iloc[24:48]):
        old=subset["dry_bulb_temperature_c"].resample("D").agg(lambda v:v.max()-v.min()).dropna()
        pd.testing.assert_series_equal(_daily_temperature_amplitude(subset),old)

def test_hf3_extreme_rankings_match_original_reduction():
    import numpy as np
    import pandas as pd
    from epw_climate_analyzer.statistics import extreme_day_summary
    index=pd.date_range("2020-02-20",periods=24*20,freq="h")
    columns=["dry_bulb_temperature_c","dew_point_temperature_c","humidity_ratio_g_kg",
             "moist_air_enthalpy_kj_kg","global_horizontal_radiation_wh_m2",
             "wind_speed_m_s","liquid_precipitation_depth_mm"]
    rng=np.random.default_rng(42)
    df=pd.DataFrame(rng.normal(50,100,(len(index),len(columns))),index=index,columns=columns)
    df.iloc[48:72]=np.nan
    df=df.drop(index[96:120])
    original=df.resample("D").agg(
        mean_dry_bulb_c=("dry_bulb_temperature_c","mean"),
        min_dry_bulb_c=("dry_bulb_temperature_c","min"),
        max_dry_bulb_c=("dry_bulb_temperature_c","max"),
        max_dew_point_c=("dew_point_temperature_c","max"),
        max_humidity_ratio_g_kg=("humidity_ratio_g_kg","max"),
        max_enthalpy_kj_kg=("moist_air_enthalpy_kj_kg","max"),
        ghi_kwh_m2=("global_horizontal_radiation_wh_m2",lambda v:v.clip(lower=0).sum()/1000.0),
        max_wind_speed_m_s=("wind_speed_m_s","max"),
        precipitation_mm=("liquid_precipitation_depth_mm","sum")).dropna(how="all")
    original.index=original.index.strftime("%Y-%m-%d")
    specs={"Coldest days":("min_dry_bulb_c",True),"Hottest days":("max_dry_bulb_c",False),
           "Highest-enthalpy days":("max_enthalpy_kj_kg",False),
           "Most humid days":("max_humidity_ratio_g_kg",False),
           "Highest-radiation days":("ghi_kwh_m2",False),"Windiest days":("max_wind_speed_m_s",False),
           "Wettest days":("precipitation_mm",False)}
    actual=extreme_day_summary(df)
    for name,(field,ascending) in specs.items():
        pd.testing.assert_frame_equal(actual[name],original.sort_values(field,ascending=ascending).head(10).round(2))


def test_production_default_mounts_supported_client_component(monkeypatch):
    monkeypatch.delenv("IGE_R246B_NAVIGATION_FRAGMENT",raising=False)
    from streamlit.testing.v1 import AppTest
    app=AppTest.from_string("""
import streamlit as st
from epw_climate_analyzer.sidebar_layout import render_nav_style,render_navigation,navigation_mode
from epw_climate_analyzer.ui_contract import NAVIGATION_PAGES
render_nav_style(st)
st.session_state["actual_mode"]=navigation_mode(st)
st.write(render_navigation(st,NAVIGATION_PAGES))
""").run(timeout=30)
    assert not list(app.exception)
    assert app.session_state["actual_mode"]=="client"
    assert app.sidebar.button(key=nav.page_button_key("Temperature"))
    app.sidebar.button(key=nav.page_button_key("Temperature")).click().run(timeout=30)
    assert not list(app.exception)
    assert app.session_state[NAVIGATION_KEY]=="Temperature"


def test_component_registration_survives_sequential_runtime_replacement(monkeypatch):
    monkeypatch.setenv("IGE_R246B_NAVIGATION_FRAGMENT","2")
    from streamlit.testing.v1 import AppTest
    script="""
import streamlit as st
from epw_climate_analyzer.sidebar_layout import render_nav_style,render_navigation
from epw_climate_analyzer.ui_contract import NAVIGATION_PAGES
render_nav_style(st)
render_navigation(st,NAVIGATION_PAGES)
"""
    for _ in range(3):
        at=AppTest.from_string(script).run(timeout=30)
        assert not list(at.exception)
        at.sidebar.button(key=nav.page_button_key("Temperature")).click().run(timeout=30)
        assert not list(at.exception)
        assert at.session_state[NAVIGATION_KEY]=="Temperature"


def test_activation_opens_climate_once_and_preserves_page_and_other_groups():
    state={NAVIGATION_KEY:"Overview",nav.LAST_PAGE:"Overview",nav.OPEN_GROUPS:("Explore",)}
    groups=nav.grouped_pages(NAVIGATION_PAGES)
    nav.request_climate_expansion(state)
    nav.sync_open_groups(state,"Climate File Source",nav.grouped_pages(("Climate File Source",)))
    assert state[nav.CLIMATE_EXPAND_PENDING] is True
    state[nav.OPEN_GROUPS]=("Explore",)
    nav.sync_open_groups(state,"Overview",groups)
    assert state[NAVIGATION_KEY]=="Overview"
    assert state[nav.OPEN_GROUPS]==("Climate","Explore")
    assert nav.CLIMATE_EXPAND_PENDING not in state
    first=nav.climate_expander_key(state,"Climate")
    other=nav.climate_expander_key(state,"Explore")
    nav.toggle_group(state,"Climate")
    nav.sync_open_groups(state,"Overview",groups)
    assert state[nav.OPEN_GROUPS]==("Explore",)
    assert nav.climate_expander_key(state,"Climate")==first
    nav.request_climate_expansion(state)
    nav.sync_open_groups(state,"Overview",groups)
    assert state[nav.OPEN_GROUPS]==("Climate","Explore")
    assert nav.climate_expander_key(state,"Climate")!=first
    assert nav.climate_expander_key(state,"Explore")==other

def test_measured_activation_keeps_admitted_temperature_route():
    state={NAVIGATION_KEY:"Temperature"}
    nav.request_climate_expansion(state)
    nav.sync_open_groups(state,"Temperature",nav.grouped_pages(("Temperature","Data Quality")))
    assert state[NAVIGATION_KEY]=="Temperature"
    assert state[nav.OPEN_GROUPS]==("Climate",)
    assert state[nav.CLIMATE_EXPAND_EPOCH]==1
