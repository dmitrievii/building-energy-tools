import pytest
import plotly.graph_objects as go
from bioclimatic.ui import _finish_field_view
from epw_climate_analyzer.charts import _zone_path_for_chart

@pytest.mark.parametrize("axes", ["T-d", "i-d"])
@pytest.mark.parametrize("pressure", [85000., 101325.])
@pytest.mark.parametrize("representation", ["points", "grid", "contour"])
def test_reference_overlay_preserves_field(axes, pressure, representation):
    fig = go.Figure()
    if representation == "points":
        fig.add_scattergl(x=[10, 20], y=[2, 8])
    else:
        fig.add_heatmap(x=[10, 20], y=[2, 8], z=[[0.2, None], [0.8, 1.]])
        if representation == "contour":
            fig.add_scatter(x=[10, 20], y=[2, 8])
    original = [trace.to_plotly_json() for trace in fig.data]
    _finish_field_view(fig, [5, 25], [0, 10], axes, pressure, False, str)
    assert len(fig.data) == len(original)
    _finish_field_view(fig, [5, 25], [0, 10], axes, pressure, True, str)
    assert tuple(fig.layout.xaxis.range) == (5, 25)
    assert tuple(fig.layout.yaxis.range) == (0, 10)
    assert fig.layout.xaxis.autorange is False
    assert fig.layout.yaxis.autorange is False
    assert [trace.to_plotly_json() for trace in fig.data[:len(original)]] == original
    assert len(fig.data) == len(original) + 14
    for z, trace in enumerate(fig.data[len(original):], 1):
        x, y = _zone_path_for_chart(z, axes, pressure)
        if axes == "i-d":
            x, y = y, x
        assert list(trace.x) == x
        assert list(trace.y) == y
        assert trace.cliponaxis is True
