"""Native navigation lifecycle fixture; no scientific payload is needed."""
import streamlit as st
from epw_climate_analyzer import sidebar_layout as nav
from epw_climate_analyzer.ui_contract import NAVIGATION_KEY,NAVIGATION_PAGES
st.session_state["runs"]=st.session_state.get("runs",0)+1
nav.render_nav_style(st)
def activate(page):
    st.session_state["active"]=True
    st.session_state[NAVIGATION_KEY]=page
    nav.request_climate_expansion(st.session_state)
st.button("Activate EPW",on_click=activate,args=("Overview",))
st.button("Activate measured",on_click=activate,args=("Temperature",))
st.checkbox("Unrelated control")
pages=NAVIGATION_PAGES if st.session_state.get("active") else ("Climate File Source",)
nav.render_navigation(st,pages)
st.text("PAGE="+st.session_state[NAVIGATION_KEY])
st.text("RUN="+str(st.session_state["runs"]))
