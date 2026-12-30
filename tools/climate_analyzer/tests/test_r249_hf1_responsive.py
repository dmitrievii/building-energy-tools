import plotly.graph_objects as go
import pytest
from epw_climate_analyzer.chart_presentation import (
    ChartPresentationSettings, apply_chart_presentation, responsive_external_labels,
)

@pytest.mark.parametrize("orientation", ["h", "v", None])
@pytest.mark.parametrize("title", [
    "Monthly precipitation-day severity",
    "Monthly outdoor-air sensible and latent energy",
    "Psychrometric chart (T-d)",
    "Monatliche Niederschlagstage nach Intensität",
    "Distribución mensual de días de precipitación",
    "Ежемесячное распределение дней с осадками",
])
def test_auto_preserves_title_and_names(orientation, title):
    fig = go.Figure(go.Bar(x=["Jan", "Feb"], y=[1, 2],
                           name="Latent dehumidification"))
    fig.update_layout(title=dict(text=title, x=0.02), xaxis_title="Month",
                      height=450, showlegend=orientation is not None)
    if orientation:
        fig.update_layout(legend=dict(orientation=orientation, y=-0.2 if orientation=="h" else 1))
    settings = ChartPresentationSettings()
    assert settings.display_dimensions() is None
    apply_chart_presentation(fig, settings)
    with responsive_external_labels(fig, settings, wrap_title=False):
        assert fig.layout.title.text == title
        assert fig.layout.title.x == 0.02
        assert fig.data[0].name.replace("<br>", " ") == "Latent dehumidification"
        assert fig.layout.width is None
        assert list(fig.data[0].y) == [1, 2]

def test_calendar_axis_typography():
    fig = go.Figure(go.Bar(x=["Jan", "Feb"], y=[1, 2]))
    fig.update_layout(yaxis_title="kg water")
    apply_chart_presentation(fig, ChartPresentationSettings(font_size=18))
    assert fig.layout.xaxis.tickfont.size == 18
    assert fig.layout.yaxis.tickfont.size == 18


def test_psychrometric_mobile_reclaims_legend_domain_and_restores_axes():
    from types import SimpleNamespace
    from epw_climate_analyzer.chart_presentation import responsive_mobile_geometry
    fig=go.Figure(go.Scatter(x=[0,20],y=[0,10],name="Zone",legend="legend2",showlegend=True))
    fig.update_layout(meta={"ige_psychrometric_cartesian":True},height=750,
        xaxis=dict(domain=[0,.72],range=[-20,50],title="Температура [°C]",side="bottom"),
        yaxis=dict(range=[0,20],title="Влагосодержание [г/кг]",side="left"),
        legend2=dict(orientation="v",x=.755,y=1))
    before=fig.to_plotly_json()
    st=SimpleNamespace(context=SimpleNamespace(headers={"User-Agent":"Android Mobile"}))
    with responsive_mobile_geometry(fig,ChartPresentationSettings(),st):
        assert tuple(fig.layout.xaxis.domain)==(0.,1.)
        assert fig.layout.yaxis.side=="left"
        assert fig.layout.yaxis.anchor=="x"
        assert not fig.layout.yaxis.title.text
        label=next(a for a in fig.layout.annotations if a.name=="ige_psych_mobile_y_title")
        assert label.text=="Влагосодержание [г/кг]"
        assert label.x==0 and label.xshift<0 and label.textangle==-90
        assert fig.layout.margin.l > abs(label.xshift)
        assert fig.layout.xaxis.side=="bottom"
        assert tuple(fig.layout.xaxis.range)==(-20,50)
        assert tuple(fig.layout.yaxis.range)==(0,20)
    assert fig.layout.xaxis.to_plotly_json()==before["layout"]["xaxis"]
    assert fig.layout.yaxis.to_plotly_json()==before["layout"]["yaxis"]
    assert not fig.layout.annotations
