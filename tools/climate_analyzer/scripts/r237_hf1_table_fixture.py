"""Real renderer with representative synthetic provider rows."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import streamlit as st
from epw_climate_analyzer.i18n import set_locale
from epw_climate_analyzer.measured_variable_table import Row, render
from epw_climate_analyzer.measured_parameter_order import Availability
st.set_page_config(layout="wide")
lang=st.query_params.get("lang","en")
country=st.query_params.get("country","AUT")
set_locale(st.session_state,lang)
a,b,q={"AUT":("tl","rf","tl_flag"),"DEU":("air_temperature:TT_TU","air_temperature:RF_TU","air_temperature"),"CHE":("tre200h0","ure200h0","")}[country]
rows=[Row(a,"°C","dry_bulb_temperature_c","mean","Air temperature at 2 m",q,q),
      Row(b,"%","relative_humidity_pct","mean","Relative humidity",q,q)]
rows.extend(Row(f"test_{i:02}","mm","total_precipitation_depth_mm","sum","Precipitation") for i in range(23))
st.title("Responsive table qualification")
rows.append(Row("zz_outside","mm","total_precipitation_depth_mm","sum","Precipitation outside selected dates"))
availability={r.code:Availability("unknown","resource") for r in rows}
availability["zz_outside"]=Availability("outside","inventory","1900-01-01","1901-01-01")
render(st,tuple(reversed(rows)),"fixture",availability=availability)
st.button("Load fixture",key="fixture_load")
with st.container(key="ordinary_form"):
    for c in st.columns(2):c.write("Normal form")
