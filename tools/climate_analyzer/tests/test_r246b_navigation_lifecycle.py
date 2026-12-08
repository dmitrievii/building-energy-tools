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

def test_client_navigation_direct_authority_and_untracked_expanders(monkeypatch):
    monkeypatch.setenv("IGE_R246B_NAVIGATION_FRAGMENT","2")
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
