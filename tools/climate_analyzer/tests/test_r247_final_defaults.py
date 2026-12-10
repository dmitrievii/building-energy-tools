"""R2.47 FINAL must reproduce the qualified explicit feature profile without overrides."""
import pytest
from epw_climate_analyzer import source_acquisition, chronological_lod, meteogram_virtual, progressive_heatmap

@pytest.mark.parametrize("module,flag",[
    (source_acquisition,"IGE_R247B_SOURCE_ACQUISITION"),
    (chronological_lod,"IGE_R247C_CHRONOLOGICAL_LOD"),
    (meteogram_virtual,"IGE_R247D_METEOGRAM"),
    (progressive_heatmap,"IGE_R247E_PROGRESSIVE_HEATMAP"),
])
def test_default_and_independent_rollback(monkeypatch,module,flag):
    monkeypatch.delenv(flag,raising=False)
    assert module.enabled() is True
    monkeypatch.setenv(flag,"1")
    assert module.enabled() is True
    monkeypatch.setenv(flag,"0")
    assert module.enabled() is False
    for other in (source_acquisition,chronological_lod,meteogram_virtual,progressive_heatmap):
        if other is not module:
            assert other.enabled() is True
