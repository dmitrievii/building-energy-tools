"""R2.36 HF2: native Folium cluster instance, batch-only template override."""
from functools import lru_cache

@lru_cache(maxsize=1)
def batch_template():
    from folium.template import Template
    return Template("""
    {% macro script(this, kwargs) %}
        var {{ this.get_name() }} = (function(){
            {{ this.callback }}
            var data = {{ this.data|tojson }};
            var cluster = L.markerClusterGroup({{ this.options|tojavascript }});
            {%- if this.icon_create_function is not none %}
            cluster.options.iconCreateFunction =
                {{ this.icon_create_function.strip() }};
            {%- endif %}
            var markers = new Array(data.length);
            for (var i = 0; i < data.length; i++) markers[i] = callback(data[i]);
            cluster.addLayers(markers);
            cluster.addTo({{ this._parent.get_name() }});
            return cluster;
        })();
    {% endmacro %}
    """)

def enable_batch_initialization(cluster):
    """Keep the native class, options, assets and render lifecycle unchanged."""
    from folium.plugins import FastMarkerCluster
    if not isinstance(cluster, FastMarkerCluster):
        raise TypeError("Batch initialization requires a native FastMarkerCluster")
    cluster._template=batch_template()
    return cluster
