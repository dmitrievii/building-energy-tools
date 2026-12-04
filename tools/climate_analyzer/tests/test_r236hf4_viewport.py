from epw_climate_analyzer import measured_map_startup as m
import folium
import pytest

def test_viewport_single_owner_and_exact_restore():
    fmap=folium.Map(location=[47.25,15.25],zoom_start=7)
    m.prepare_persistent_host(fmap)
    source=fmap.get_root().render()
    assert fmap.options["trackResize"] is False
    assert "owner.setView(exact.center,exact.zoom" in source
    assert "owner.invalidateSize({pan:true,animate:false})" in source
    assert "owner.on(\"moveend zoomend\",remember)" in source
    assert "window.__r236ViewportReady=false" in source
    assert "observer.observe(frame)" in source

def test_transient_slots_restore_on_exception():
    assert m.current_map_slots() is None
    with pytest.raises(RuntimeError):
        with m.map_slots({"body":"test"}):
            assert m.current_map_slots()=={"body":"test"}
            with m.map_slots({"body":"nested"}):
                assert m.current_map_slots()=={"body":"nested"}
            assert m.current_map_slots()=={"body":"test"}
            raise RuntimeError("test")
    assert m.current_map_slots() is None

def test_installed_component_resource_discovery():
    paths=m.component_resource_paths()
    assert len(paths)==1
    assert paths[0].startswith("static/js/main.") and paths[0].endswith(".js")
