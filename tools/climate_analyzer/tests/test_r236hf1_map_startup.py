from epw_climate_analyzer.measured_map_startup import enable_batch_initialization, batch_template
from epw_climate_analyzer.measured_session import map_projection
import pandas as pd

def test_batch_cluster_preserves_contract():
    import folium
    from folium.plugins import FastMarkerCluster
    rows=[[47.,15.,0,"A"],[48.,16.,1,"B"]]
    callback="function(row){return L.circleMarker([row[0],row[1]]).bindTooltip(row[3]);}"
    m=folium.Map()
    g=folium.FeatureGroup().add_to(m)
    c=FastMarkerCluster(rows,callback=callback,chunkedLoading=True,disableClusteringAtZoom=9,
        icon_create_function="function(cluster){return L.divIcon({html: cluster.getChildCount()});}")
    original_options=dict(c.options)
    assert enable_batch_initialization(c) is c
    assert type(c) is FastMarkerCluster
    assert c.options==original_options
    c.add_to(g)
    script=m.get_root().render()
    assert "cluster.addLayers(markers)" in script
    assert "marker.addTo(cluster)" not in script
    assert "bindTooltip(row[3])" in script
    assert '"chunkedLoading": true' in script
    assert '"disableClusteringAtZoom": 9' in script
    assert "cluster.options.iconCreateFunction" in script
    assert "leaflet.markercluster" in script
    assert "tojavascript" in batch_template().environment.filters
    assert c.options["chunkedLoading"] is True
    # Native unmodified instances must keep their original template, including
    # the Find Climate and local candidate branches.
    legacy=folium.Map()
    FastMarkerCluster(rows,callback=callback).add_to(legacy)
    assert "marker.addTo(cluster)" in legacy.get_root().render()
    assert "cluster.addLayers(markers)" not in legacy.get_root().render()

def test_batch_override_rejects_non_native_layer():
    import folium
    import pytest
    with pytest.raises(TypeError,match="native FastMarkerCluster"):
        enable_batch_initialization(folium.FeatureGroup())

def test_projection_order_and_labels():
    f=pd.DataFrame([dict(station_id="001",station_group_id="geosphere:001",name="A",latitude=47.,longitude=15.,
                         provider="geosphere",country="AUT",dataset="GeoSphere Austria",elevation_m=320.,
                         valid_from="2000-01-01",valid_to="2025-01-01"),
                    dict(station_id="002",station_group_id="dwd:002",name="B",latitude=48.,longitude=16.,
                         provider="dwd",country="DEU",dataset="DWD")])
    groups,payload=map_projection(("r236hf1-fixture",),f)
    assert payload==[[47.,15.,0,"A · ID 001 · 320 m · validity 2000-01-01 → 2025-01-01 — AUT"],
                     [48.,16.,1,"B · ID 002 · DWD — DEU"]]
    assert list(groups.station_group_id)==["geosphere:001","dwd:002"]
