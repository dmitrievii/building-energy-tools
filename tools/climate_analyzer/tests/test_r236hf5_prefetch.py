from epw_climate_analyzer import measured_map_startup as m
from unittest.mock import patch

def test_registered_prefetch_imports_component_before_path_discovery():
    m.registered_component_resources.cache_clear()
    calls=[]
    def optional(label,loader):
        calls.append(("register",label));return loader()
    def discover():
        calls.append(("discover",));return ("static/js/main.test.js",)
    try:
        with patch("epw_climate_analyzer.startup_runtime.optional_import",side_effect=optional),patch.object(m,"component_resource_paths",side_effect=discover):
            assert m.registered_component_resources()==("static/js/main.test.js",)
            assert m.registered_component_resources()==("static/js/main.test.js",)
        assert calls==[("register","Folium"),("discover",)]
    finally:m.registered_component_resources.cache_clear()
