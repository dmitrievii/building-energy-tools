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
    # Leaflet's own window resize handler can invalidate the size at 0x0
    # while the retained Streamlit host is hidden. One explicit observer
    # owns resizing and restores the last valid geographic view.
    fmap.options["trackResize"]=False
    class RetainedMapResize(MacroElement):
        _template=Template("""
        {% macro script(this, kwargs) %}
        (function() {
            var owner = {{ this._parent.get_name() }};
            var host = owner.getContainer();
            if (typeof ResizeObserver === "undefined") return;
            var oldW=host.clientWidth, oldH=host.clientHeight;
            var saved={center:owner.getCenter(),zoom:owner.getZoom()};
            var restoring=false, hidden=false, queued=false;
            var frame=null;
            try { frame=window.frameElement; } catch (_) {}
            function visible() {
                if (host.clientWidth<=0 || host.clientHeight<=0) return false;
                if (frame) {
                    var r=frame.getBoundingClientRect();
                    if (r.width<=0 || r.height<=0) return false;
                }
                return true;
            }
            window.__r236ViewportReady=true;
            function remember() {
                if (!restoring && !hidden && visible()) {
                    saved={center:owner.getCenter(),zoom:owner.getZoom()};
                }
            }
            owner.on("moveend zoomend",remember);
            function repair() {
                queued=false;
                if (!visible()) {
                    hidden=true;
                    window.__r236ViewportReady=false;
                    return;
                }
                var w=host.clientWidth,h=host.clientHeight;
                if (!hidden && w===oldW && h===oldH) {
                    window.__r236ViewportReady=true;
                    return;
                }
                restoring=true;
                window.__r236ViewportReady=false;
                var exact=saved;
                oldW=w;oldH=h;
                owner.invalidateSize({pan:true,animate:false});
                var actual=owner.getCenter();
                if (owner.getZoom()!==exact.zoom ||
                    Math.abs(actual.lat-exact.center.lat)>1e-10 ||
                    Math.abs(actual.lng-exact.center.lng)>1e-10) {
                    owner.setView(exact.center,exact.zoom,{animate:false,reset:true});
                }
                saved=exact;
                restoring=false;hidden=false;
                window.__r236ViewportReady=true;
            }
            function schedule() {
                if (!visible()) {
                    hidden=true;window.__r236ViewportReady=false;
                    return;
                }
                if (!queued) {
                    queued=true;
                    window.__r236ViewportReady=false;
                    requestAnimationFrame(repair);
                }
            }
            var observer=new ResizeObserver(schedule);
            observer.observe(host);
            if (frame) observer.observe(frame);
            window.addEventListener("pagehide",function(){
                observer.disconnect();owner.off("moveend zoomend",remember);
            },{once:true});
        })();
        {% endmacro %}
        """)
        def __init__(self):
            super().__init__()
            self._name="RetainedMapResize"
    RetainedMapResize().add_to(fmap)
    return fmap

# Context-local, transient layout target. Preserve the public no-argument
# render function and isolate simultaneous Streamlit script threads.
from contextvars import ContextVar
from contextlib import contextmanager
_map_slots=ContextVar("r236_map_slots",default=None)

def current_map_slots():
    return _map_slots.get()

@contextmanager
def map_slots(slots):
    token=_map_slots.set(slots)
    try:yield
    finally:_map_slots.reset(token)

@lru_cache(maxsize=1)
def component_resource_paths():
    """Discover the installed pinned component bundle, without importing it."""
    from importlib.util import find_spec
    from pathlib import Path
    spec=find_spec("streamlit_folium")
    if spec is None or spec.origin is None:return ()
    build=Path(spec.origin).parent/"frontend"/"build"
    paths=sorted(str(p.relative_to(build)).replace("\\","/") for p in (build/"static"/"js").glob("main.*.js"))
    return tuple(paths[:1])

@lru_cache(maxsize=1)
def _preloader():
    from pathlib import Path
    from streamlit.components.v1 import declare_component
    return declare_component("measured_map_preload",path=str(Path(__file__).parent/"measured_map_preload_component"))

@lru_cache(maxsize=1)
def registered_component_resources():
    """Register pinned component route once, before issuing asset hints."""
    from importlib import import_module
    from .startup_runtime import optional_import
    optional_import("Folium",lambda:import_module("streamlit_folium"))
    return component_resource_paths()

def preload_resources():
    """Static asset hints only; no catalogue or map construction."""
    paths=registered_component_resources()
    if paths:
        _preloader()(paths=list(paths),key="_r236_resource_preloader",default=None)
