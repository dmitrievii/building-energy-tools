"""R2.36 HF3: retained map descriptor, resource ownership and JS lifecycle."""
import folium
import pandas as pd
from folium.plugins import FastMarkerCluster
from epw_climate_analyzer import measured_map_startup as m

def test_persistent_host_only_uses_leaflet_and_cluster_resources():
    native_js=list(folium.Map.default_js);native_css=list(folium.Map.default_css)
    fmap=folium.Map(location=[47,15])
    m.enable_batch_initialization(FastMarkerCluster([[47,15,0,"A"]])).add_to(fmap)
    assert m.prepare_persistent_host(fmap) is fmap
    html=fmap.get_root().render()
    assert "leaflet.js" in html and "leaflet.markercluster.js" in html
    assert "jquery" not in html and "bootstrap" not in html and "awesome-markers" not in html
    assert "ResizeObserver" in html and "invalidateSize" in html and "observer.disconnect()" in html
    assert "cluster.addLayers(markers)" in html
    assert folium.Map.default_js==native_js and folium.Map.default_css==native_css

def test_single_session_map_descriptor_reused_and_cleared():
    state={}
    g=pd.DataFrame({"station_group_id":["geosphere:1"],"latitude":[47.],"longitude":[15.]})
    p=[[47.,15.,0,"A"]]
    kw=dict(center=[47.,15.],zoom=7,threshold=9,selected="geosphere:1",epoch=2)
    assert m.retain_map(state,g,p,**kw)
    before=state[m.MAP_STATE]
    assert before["groups"] is g and before["payload"] is p
    assert 0<before["bytes"]<=m.MAP_BUDGET
    assert m.retain_map(state,g,p,**dict(kw,selected="geosphere:2"))
    assert state[m.MAP_STATE]["bytes"]==before["bytes"]
    assert state[m.MAP_STATE]["selected"]=="geosphere:2"
    assert len(state)==1
    m.clear_retained_map(state)
    assert not state

def test_oversized_map_not_retained(monkeypatch):
    state={}
    monkeypatch.setattr(m,"MAP_BUDGET",1)
    assert not m.retain_map(state,pd.DataFrame({"a":[1]}),[[47.,15.,0,"A"]],
        center=[47.,15.],zoom=7,threshold=9,selected="geosphere:1",epoch=0)
    assert m.MAP_STATE not in state
