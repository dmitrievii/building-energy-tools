"""Real Streamlit controls and application meteogram renderer; synthetic source."""
import streamlit as st
import pandas as pd
import numpy as np
from epw_climate_analyzer import meteogram_virtual as v
from epw_climate_analyzer.measured_science import Field
from epw_climate_analyzer.timeseries import OverlaySeries
from epw_climate_analyzer.measured_memory import operation
from epw_climate_analyzer.i18n import set_locale
from epw_climate_analyzer.chart_presentation import install_global_chart_presentation
from scripts.r247a_census import dates,labels
import app

st.set_page_config(layout="wide")
set_locale(st.session_state,"en")
st.session_state[app.NAVIGATION_KEY]="Time Series and Overlay"
install_global_chart_presentation(st)
@st.cache_resource
def fixture():
    first,last=dates(47);idx=labels(first,last,"hourly");x=np.arange(len(idx))
    fields={};specs=[]
    for i in range(6):
        y=np.round(10+np.sin(x*.01+i)*20,4);y[i::157]=np.nan
        fields[str(i)]=Field(str(i),"dry_bulb_temperature_c","°C","mean","hourly","fixture",pd.Series(y,index=idx))
        specs.append(OverlaySeries("T"+str(i),"native:"+str(i),"°C","Native"))
    return specs,fields
specs,fields=fixture()
st.session_state["_mem_r2_chart_ordinal"]=0
st.session_state["_plotly_element_counter"]=0
with operation("R247D browser fixture",16*1024**2):
    app.render_native_meteogram(specs,fields,"en","fixture","Native reference observations.")
