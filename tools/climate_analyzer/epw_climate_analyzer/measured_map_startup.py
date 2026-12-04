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

# R2.36 HF3: one session-owned measured map descriptor. The iframe is
# rendered at a stable delta path even when another source mode is active.
# No mutable Folium instances, provider data or user observations retained.
MAP_STATE="_r236_retained_measured_map"
MAP_BUDGET=8*1024**2

def retain_map(state,groups,payload,*,center,zoom,threshold,selected,epoch):
    from .byte_cache import estimate_bytes
    prior=state.get(MAP_STATE)
    same=prior is not None and prior["groups"] is groups and prior["payload"] is payload
    size=prior["bytes"] if same else estimate_bytes((groups,payload))
    if size is None or size>MAP_BUDGET:
        state.pop(MAP_STATE,None)
        return False
    state[MAP_STATE]=dict(groups=groups,payload=payload,center=tuple(center),
        zoom=int(zoom),threshold=int(threshold),selected=selected,epoch=int(epoch),bytes=size)
    return True

def clear_retained_map(state):
    state.pop(MAP_STATE,None)

def prepare_persistent_host(fmap):
    """Only dependencies actually used by the measured circle-marker map.

    Map, OpenStreetMap tile layer, tooltip, scale, zoom and MarkerCluster need
    Leaflet and MarkerCluster, not Bootstrap, jQuery or AwesomeMarkers.
    Instance lists are replaced, never mutate Folium's class defaults.
    """
    from branca.element import MacroElement, Template
    fmap.default_js=[(name,url) for name,url in fmap.default_js if name=="leaflet"]
    fmap.default_css=[(name,url) for name,url in fmap.default_css if name=="leaflet_css"]
    if len(fmap.default_js)!=1 or len(fmap.default_css)!=1:
        raise ValueError("Unexpected native Folium Leaflet dependency contract")
    class RetainedMapResize(MacroElement):
        _template=Template("""
        {% macro script(this, kwargs) %}
        (function() {
            var owner = {{ this._parent.get_name() }};
            var host = owner.getContainer();
            if (typeof ResizeObserver === "undefined") return;
            var oldW = host.clientWidth, oldH = host.clientHeight;
            var observer = new ResizeObserver(function() {
                var w = host.clientWidth, h = host.clientHeight;
                if (w === oldW && h === oldH) return;
                oldW = w; oldH = h;
                if (w > 0 && h > 0) requestAnimationFrame(function(){
                    owner.invalidateSize({pan: false, animate: false});
                });
            });
            observer.observe(host);
            window.addEventListener("pagehide", function(){observer.disconnect();}, {once:true});
        })();
        {% endmacro %}
        """)
        def __init__(self):
            super().__init__()
            self._name="RetainedMapResize"
    RetainedMapResize().add_to(fmap)
    return fmap
