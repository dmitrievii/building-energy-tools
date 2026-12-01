import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import streamlit as st
from epw_climate_analyzer.geographic_ui import render_geographic_search
from epw_climate_analyzer.i18n.locale import set_locale
st.set_page_config(layout="wide")
set_locale(st.session_state,st.radio("Locale",["en","de","es","ru"],horizontal=True))
result=render_geographic_search(st,namespace="browser")
st.write(f"selected-id={result.geonameid if result else 'none'}")
