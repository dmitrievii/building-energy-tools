"""Real Streamlit widget/Plotly/export component qualification harness.

Uses the same candidate builder, viewport controls and application chart
publication/export functions; avoids the unrelated station catalogue UI.
"""
import os
import streamlit as st
import pandas as pd
import numpy as np
from epw_climate_analyzer import chronological_lod as lod,universal_overlay as u
from epw_climate_analyzer.measured_science import Field
from epw_climate_analyzer.timeseries import OverlaySeries
from epw_climate_analyzer.measured_memory import operation
from scripts.r247a_census import dates,labels
import app

st.set_page_config(layout="wide")
from epw_climate_analyzer.i18n import set_locale
set_locale(st.session_state,"en")
st.session_state[app.NAVIGATION_KEY]="Time Series and Overlay"
from epw_climate_analyzer.chart_presentation import install_global_chart_presentation
install_global_chart_presentation(st)
@st.cache_resource
def fixture():
    first,last=dates(47)
    idx=labels(first,last,"hourly")
    v=np.round(10+np.sin(np.arange(len(idx))*.01)*20,4);v[::157]=np.nan
    return Field("T","dry_bulb_temperature_c","°C","mean","hourly","fixture",pd.Series(v,index=idx))
f=fixture();fields={"t":f};specs=[OverlaySeries("Temperature","native:t","°C","Native")]
st.session_state["_mem_r2_chart_ordinal"]=0
st.session_state["_plotly_element_counter"]=0
with operation("R247C browser fixture",16*1024**2):
    view=lod.viewport_controls(st,specs,fields,"en","fixture")
    fig,_=u.build(pd.DataFrame(index=f.values.index[:0]),specs,fields,"Overlaid axes",viewport=view)
    app.render_plot(fig,"Source observations; filtered CSV retains all source values.",
                    exact_export=lambda:u.exact_native_export(specs,fields))
    st.text("R247C "+str(fig.data[0].meta["r247c_lod"]["mode"]))
