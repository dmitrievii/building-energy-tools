"""R2.36 HF1 bulk admission, inherited Folium assets and marker contract."""
from functools import lru_cache

@lru_cache(maxsize=1)
def batch_cluster_type(base):
    from branca.element import Template
    class MeasuredBatchCluster(base):
        _template=Template("""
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
    return MeasuredBatchCluster
