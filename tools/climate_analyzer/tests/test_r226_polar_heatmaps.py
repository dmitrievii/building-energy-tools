"""R2.26 seam, mask and optional calendar guide regression tests."""
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import pytest

from epw_climate_analyzer.circular_contours import angular_cell_edges, prepare_grid, STATUS
from epw_climate_analyzer.circular_heatmap import eligible, apply, restore, CALENDAR_ANGLE, CLOCK_ANGLE
from epw_climate_analyzer.heatmap_controls import get_preferences, save_preferences, STORE


@pytest.mark.parametrize("n", [12, 52, 53, 365, 366])
@pytest.mark.parametrize("periodic", [False, True])
def test_angular_edges(n, periodic):
    original = np.tile(np.arange(n, dtype=float), (24, 1))
    original[1, 0] = np.nan
    original[2, -1] = np.nan
    grid = np.c_[original, original[:, :1]] if periodic else original
    x = np.arange(grid.shape[1]) + .5
    coords, extended = angular_cell_edges(x, grid, n, periodic)
    assert coords[0] == 0 and coords[-1] == n
    np.testing.assert_equal(extended[:, 1:-1], original)
    assert np.isnan(extended[1, 0]) and np.isnan(extended[2, -1])
    if periodic:
        assert extended[0, 0] == extended[0, -1] == (n - 1) / 2
    else:
        assert extended[0, 0] == 0 and extended[0, -1] == n - 1


def figure(period, n, pooled):
    x = list(range(1, n + 1))
    if period == "day" and not pooled:
        x = pd.date_range("2025-01-01", periods=n).strftime("%Y-%m-%d").tolist()
    if period == "week" and not pooled:
        x = [f"2025-W{i:02d}" for i in x]
    z = 10 + 5*np.sin(np.arange(n)[None, :]*2*np.pi/n) + np.arange(24)[:, None]*.4
    fig = go.Figure(go.Heatmap(x=x,y=list(range(24)),z=z,colorscale="Viridis",
        colorbar=dict(title="°C"),meta={"heatmap_semantics":"continuous"}))
    fig.update_layout(xaxis_title=period,yaxis_title="Hour",
        meta={"period_time_basis":"Calendar profile" if pooled else "Chronological",
              "period_source_years":[2025,2025]})
    return fig, z


@pytest.mark.parametrize("period,n,pooled", [
    ("month",12,True), ("month",12,False), ("week",53,True),
    ("week",52,False), ("day",366,True), ("day",365,False),
])
def test_render_and_restore(period, n, pooled):
    fig, original = figure(period,n,pooled)
    assert eligible(fig) is not None
    apply(fig, mode="Contours", interval=5, boundary_guides=True)
    assert fig.layout.meta[STATUS]["mode"] == "Contours"
    assert fig.layout.meta[STATUS]["periodic"] == pooled
    guide = [t for t in fig.data if isinstance(t.meta,dict) and t.meta.get("circular_boundary_guides")]
    assert len(guide) == 1
    assert len(guide[0].theta) == n*3
    np.testing.assert_allclose(guide[0].theta[::3], np.arange(n)*360/n)
    bands = [t for t in fig.data if isinstance(t.meta,dict) and t.meta.get("circular_contour_band")]
    angles = [a for t in bands for a in t.theta if a is not None]
    assert min(angles) == 0 and max(angles) == 360
    apply(fig, mode="Contours", interval=5, boundary_guides=False)
    assert not fig.layout.meta[STATUS]["boundary_guides"]
    assert not any(isinstance(t.meta,dict) and t.meta.get("circular_boundary_guides") for t in fig.data)
    apply(fig, mode="Tiles")
    assert len([t for t in fig.data if t.type=="barpolar"]) == 1
    assert not fig.layout.meta[STATUS]["boundary_guides"]
    restore(fig)
    assert len(fig.data) == 1
    np.testing.assert_equal(np.asarray(fig.data[0].z), original)


def test_hybrid_and_clock_arrangement():
    fig, _ = figure("month",12,True)
    apply(fig,mode="Tiles + contour lines",interval=5)
    assert fig.layout.meta[STATUS]["boundary_guides"]
    apply(fig,CLOCK_ANGLE,mode="Contours",interval=5)
    assert fig.layout.meta[STATUS]["mode"] == "Contours"
    assert not fig.layout.meta[STATUS]["boundary_guides"]


def test_preference_upgrade():
    state = {STORE:{"old":{"mode":"Contours"}}}
    p = get_preferences(state,"old")
    assert p["boundary_guides"] is True
    p["boundary_guides"] = False
    save_preferences(state,"old",p)
    assert get_preferences(state,"old")["boundary_guides"] is False
    assert get_preferences(state,"other")["boundary_guides"] is True
