"""Browser fixture using actual provider UI helpers and reviewed EPW catalog.
No weather acquisition; GeoSphere metadata is controlled; point picker is real.
"""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import pandas as pd
import streamlit as st
from epw_climate_analyzer.i18n.locale import set_locale
from epw_climate_analyzer.geographic_ui import render_geographic_search
from epw_climate_analyzer.geographic_provider_ui import nearest_candidates,show_nearest
from epw_climate_analyzer.geographic_targets import climates_for_ranked_groups,DISTANCE
from epw_climate_analyzer.station_group_snapshot import load_station_group_snapshot,load_station_group_snapshot_manifest
from epw_climate_analyzer.catalog_runtime import load_production_station_catalog
from epw_climate_analyzer import location_picker
st.set_page_config(layout="wide")
set_locale(st.session_state,st.radio("Locale",["en","de","es","ru"],horizontal=True))
route=st.radio("Route",["OneBuilding","GeoSphere","Compare","Generate","Interpolate"])
st.text("route-ready="+route)
@st.cache_data
def catalog():
    m=load_station_group_snapshot_manifest()
    return load_station_group_snapshot(m.catalog_version,m.catalog_sha256),load_production_station_catalog()
if route in ("Generate","Interpolate"):
    # Do not call external elevation service in qualification.
    location_picker.resolve_point_elevation=lambda state:None
    point=location_picker.render_point_picker(st,purpose="interpolation" if route=="Interpolate" else "background")
    st.text(f"point={point[0]:.5f},{point[1]:.5f}")
else:
    target=render_geographic_search(st,namespace=route,country_code="AT" if route=="GeoSphere" else None)
    if target:
        if route=="GeoSphere":
            table=pd.DataFrame({"station_id":["105","200"],"name":["Graz","Vienna"],"state":["Steiermark","Wien"],"latitude":[47.07,48.2],"longitude":[15.44,16.37]})
            id_col="station_id"
        else:
            table,rows=catalog();id_col="station_group_id"
        ranked=nearest_candidates(st,table,target,id_column=id_col)
        show_nearest(st,ranked,id_column=id_col)
        st.text(f"target={target.geonameid};nearest={ranked.iloc[0][id_col]};count={len(ranked)}")
        if route=="Compare":
            variants=climates_for_ranked_groups(rows,ranked)
            st.text(f"variants={len(variants)};expected={int(ranked.climate_count.sum())}")
st.text("weather-requests=0")
