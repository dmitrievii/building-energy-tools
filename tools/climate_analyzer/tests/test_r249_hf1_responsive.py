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
