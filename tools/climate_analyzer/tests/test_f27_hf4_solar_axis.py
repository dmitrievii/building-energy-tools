import plotly.graph_objects as go
import pytest
from epw_climate_analyzer.charts import solar_profile_axis

@pytest.mark.parametrize("column,peak",[
    ("global_horizontal_radiation_wh_m2",925.),
    ("direct_normal_radiation_wh_m2",927.29),
    ("diffuse_horizontal_radiation_wh_m2",925.),
    ("poa_global_wh_m2",927.29),
    ("poa_direct_wh_m2",925.),
    ("poa_sky_diffuse_wh_m2",927.29),
    ("poa_ground_diffuse_wh_m2",925.),
])
def test_equal_solar_scale(column,peak):
    fig=go.Figure([go.Scatter(y=[0,peak]),go.Scatter(y=[0,250])])
    solar_profile_axis(fig,column,"Wh/m²")
    assert tuple(fig.layout.yaxis.range)==(0.,1000.)
    assert fig.layout.yaxis.dtick==100.
    assert tuple(fig.data[0].y)==(0,peak)

def test_totals_and_other_quantities():
    fig=go.Figure(go.Scatter(y=[0,150000]))
    solar_profile_axis(fig,"poa_global_wh_m2","Wh/m²")
    assert fig.layout.yaxis.range[1]>=150000
    other=go.Figure(go.Scatter(y=[-10,30]))
    solar_profile_axis(other,"dry_bulb_temperature_c","°C")
    assert other.layout.yaxis.dtick is None
    zero=go.Figure(go.Scatter(y=[0,0]))
    solar_profile_axis(zero,"poa_global_wh_m2","Wh/m²")
    assert tuple(zero.layout.yaxis.range)==(0.,1.)
