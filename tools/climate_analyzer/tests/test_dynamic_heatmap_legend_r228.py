"""R2.28 regression contracts: outward limits and untouched scientific scale."""
import numpy as np
import plotly.graph_objects as go
import pytest
from epw_climate_analyzer.dynamic_heatmap_legend import (
    apply, restore, crop_palette, rounded_bounds, rounding_step, LAYER)


@pytest.mark.parametrize("lo,hi,step,expected",[
    (22.3,31.7,5,(20,35)), (13.2,21.8,5,(10,25)),
    (-13.2,-2.1,5,(-15,0)), (0,0,5,(0,5)), (20,25,5,(20,25)), (.29,.31,.01,(.29,.31)),
])
def test_outward(lo,hi,step,expected):
    assert rounded_bounds(lo,hi,step)==expected


def test_unit_policy():
    assert rounding_step("", "°C",22,32)==5
    assert rounding_step("", "g/kg",13,22)==5
    assert rounding_step("", "%",50,100)==5
    assert rounding_step("", "m/s",0,6)==1
    assert rounding_step("", "kg/m³",1.14,1.19)==.01


def figure():
    fig=go.Figure(go.Heatmap(z=[[22.3,31.7],[24,np.nan]],x=[1,2],y=[0,1],
        coloraxis="coloraxis",meta={"heatmap_quantity":"dry_bulb_temperature_c","heatmap_semantics":"continuous"}))
    fig.update_layout(coloraxis=dict(cmin=-15,cmax=32,colorscale=[[0,"#0000ff"],[1,"#ff0000"]],colorbar=dict(title="°C")))
    return fig


def test_shared_mapping_unchanged_idempotent():
    fig=figure()
    before=fig.layout.coloraxis.to_plotly_json()
    apply(fig)
    assert len(fig.data)==2 and fig.data[-1].meta[LAYER]
    assert fig.data[-1].marker.cmin==20 and fig.data[-1].marker.cmax==35
    assert fig.layout.coloraxis.showscale is False
    after=fig.layout.coloraxis.to_plotly_json()
    after.pop("showscale")
    assert before==after
    np.testing.assert_equal(np.asarray(fig.data[0].z),[[22.3,31.7],[24,np.nan]])
    apply(fig)
    assert len(fig.data)==2
    restore(fig)
    assert len(fig.data)==1 and fig.layout.coloraxis.to_plotly_json()==before


def test_categorical_unchanged():
    fig=figure()
    fig.data[0].meta={"heatmap_semantics":"categorical"}
    apply(fig)
    assert len(fig.data)==1


def test_palette_preserves_breakpoints_and_saturates():
    scale=crop_palette([[0,"blue"],[.5,"green"],[1,"red"]],0,30,10,35)
    assert scale[1][0]==pytest.approx(.2)
    assert scale[1][1]=="green"
    assert scale[-1]==[1.,"red"]
    assert scale[-2][1]=="red"


def test_repeated_stops():
    scale=crop_palette([[0,"blue"],[.5,"blue"],[.5,"red"],[1,"red"]],0,20,5,15)
    assert scale[1:3]==[[.5,"blue"],[.5,"red"]]

def test_constant_missing_and_local():
    fig=go.Figure(go.Heatmap(z=[[0,0],[0,np.nan]], x=[1,2],y=[0,1],zmin=0,zmax=100,
        colorscale="Viridis",colorbar=dict(title="%"),meta={"heatmap_semantics":"continuous"}))
    apply(fig)
    assert fig.data[-1].marker.cmin==0 and fig.data[-1].marker.cmax==5
    assert fig.data[0].zmin==0 and fig.data[0].zmax==100
    restore(fig)
    assert len(fig.data)==1
    fig.data[0].z=[[np.nan,np.nan],[np.nan,np.nan]]
    apply(fig)
    assert len(fig.data)==1


def test_circular_shared_axis():
    from epw_climate_analyzer.heatmap_presentation import apply_heatmap_presentation
    fig=figure()
    fig.update_xaxes(title_text="Week")
    fig.update_yaxes(title_text="Hour")
    apply_heatmap_presentation(fig,geometry="Circular",dynamic_legend=True)
    assert fig.data[-1].type=="scatterpolar" and fig.data[-1].meta[LAYER]
    assert fig.data[-1].marker.cmin==20 and fig.data[-1].marker.cmax==35
    apply_heatmap_presentation(fig,geometry="Cartesian",dynamic_legend=True)
    assert len(fig.data)==2 and fig.data[-1].type=="scatter"
    assert fig.layout.coloraxis.cmin==-15 and fig.layout.coloraxis.cmax==32
