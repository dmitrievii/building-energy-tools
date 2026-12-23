import numpy as np
import pytest
import plotly.graph_objects as go
from bioclimatic.ui import _add_strategy_layer, _finish_field_view
from bioclimatic.probability_fields import Cell

@pytest.mark.parametrize("representation", ["points", "grid", "contour"])
@pytest.mark.parametrize("axes", ["T-d", "i-d"])
def test_all_strategy_layers(representation, axes):
    fig = go.Figure()
    edges = np.array([0., 1., 2.])
    for strategy in range(1, 17):
        cells = {(0,0): Cell(strategy, 16-strategy), (1,0): Cell(0,16),
                 (0,1): Cell(16,0), (1,1): Cell(0,16)}
        _add_strategy_layer(fig, strategy, str(strategy), representation,
                            [(0,.5,.5,True),(1,1.5,.5,None)],
                            cells, edges, edges, "probability", .5, str)
    traces = [t for t in fig.data if t.showlegend is not False]
    assert len(traces) == 16
    assert len({t.legendgroup for t in traces}) == 16
    if representation == "grid":
        assert [t.z[0][0] for t in traces] == [i/16 for i in range(1,17)]
    _finish_field_view(fig, edges, edges, axes, 101325., True, str)
    assert tuple(fig.layout.xaxis.range) == (0.,2.)
    assert all(t.legend == "legend2" for t in fig.data[-14:])
