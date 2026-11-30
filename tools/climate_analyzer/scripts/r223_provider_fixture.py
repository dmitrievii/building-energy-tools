"""Real Streamlit request-form/fragment browser fixture. No network acquisition.
The metadata, provider transport and climate activation are deterministic stubs;
the application request-boundary and monthly surface are the production functions.
"""
from datetime import date
import json
from types import SimpleNamespace
import pandas as pd
import streamlit as st
from epw_climate_analyzer.i18n.ui import render_language_selector
from epw_climate_analyzer.i18n.provider import provider_text
from epw_climate_analyzer.geosphere_request_form import install_geosphere_request_form,STAGED_REQUEST_KEY,COMMITTED_REQUEST_KEY
from epw_climate_analyzer.geosphere_monthly_request_surface import install_monthly_request_surface
from epw_climate_analyzer.source_parity_variable_form_compat import install_geosphere_variable_form_compat
from epw_climate_analyzer.source_parity_monthly_selection_state import _SELECTION_STATE_KEY,_FLAG_STATE_KEY,_PARAMETER_SET_EPOCH_KEY
render_language_selector(st)
resource=str(st.query_params.get("resource","klima-v2-1h"))
assert resource in ("klima-v2-10min","klima-v2-1h","klima-v2-1m")
monthly=resource=="klima-v2-1m"
provider="tl_mittel" if monthly else "tl"
st.session_state["geosphere_resource_id"]=resource
st.session_state["geosphere_selected_station_id"]="105"
if "fixture_initialized" not in st.session_state:
    st.session_state["fixture_initialized"]=True
    st.session_state["geosphere_start_date"]=date(2020,1,1)
    st.session_state["geosphere_end_date"]=date(2020,12,31)
    st.session_state[_SELECTION_STATE_KEY]={provider:True}
    st.session_state[_FLAG_STATE_KEY]={provider:True}
    st.session_state["fixture_calls"]=0
station=SimpleNamespace(station_id="105",name="Graz",valid_from="1900-01-01",valid_to="2025-12-31")
params={provider:SimpleNamespace(long_name="Air temperature",description="Mean air temperature",unit="°C")}
supported={provider:SimpleNamespace(canonical_name="dry_bulb_temperature_c",description="Air temperature")}
bundle=({},supported,[station],pd.DataFrame({"station_id":["105"],"name":["Graz"],"state":["Steiermark"]}),{},params)
def load(**kwargs):
    st.session_state["fixture_calls"]+=1
    st.session_state["fixture_transport"]={"station":str(kwargs["station"].station_id),"variables":list(kwargs["canonical_variables"])}
    return {"controlled":True}
legacy=SimpleNamespace(cached_geosphere_metadata_bundle=lambda:bundle,provider_parameters_with_quality_flags=lambda metadata,providers:tuple(providers)+(provider+"_flag",),estimate_geosphere_datapoints=lambda *a:12,plan_geosphere_queries=lambda *a:[{}],fetch_geosphere_station_dataset=load,set_active_canonical_climate=lambda data:None)
def original(*_):
    cols=st.columns(2)
    cols[0].date_input("From date (UTC)",key="geosphere_start_date",min_value=date(1900,1,1),max_value=date(2025,12,31))
    cols[1].date_input("Through date (UTC)",key="geosphere_end_date",min_value=date(1900,1,1),max_value=date(2025,12,31))
    table=pd.DataFrame({"Provider":[provider],"Selected":[True],"Quality flag":[True],"Measured variable":["Air temperature"],"Canonical field":["dry_bulb_temperature_c"]})
    st.data_editor(table,key="geosphere_variable_editor::fixture",disabled=["Provider","Measured variable","Canonical field"])
    if st.button("Load measured GeoSphere interval",key="load_geosphere_interval"):
        load(station=station,canonical_variables=[provider])
parity=SimpleNamespace(st=st,_render_geosphere_resource_selector=original,_cached_geosphere_resource_bundle=lambda *_:bundle)
install_geosphere_variable_form_compat(parity)
install_geosphere_request_form(parity)
install_monthly_request_surface(parity)
parity._render_geosphere_resource_selector(legacy,original)
st.text("F3B:"+json.dumps({"calls":st.session_state["fixture_calls"],"staged":st.session_state.get(STAGED_REQUEST_KEY),"committed":st.session_state.get(COMMITTED_REQUEST_KEY),"transport":st.session_state.get("fixture_transport"),"epoch":st.session_state.get(_PARAMETER_SET_EPOCH_KEY,0)},sort_keys=True))
