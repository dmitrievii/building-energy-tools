import pandas as pd
import pytest

from epw_climate_analyzer.degree_metrics import degree_metric_table
from epw_climate_analyzer.residual_findings import temperature_threshold_figure
from epw_climate_analyzer.p3_comfort import condensation_margin


def test_degree_independent_reference():
    df = pd.DataFrame({"dry_bulb_temperature_c": [10., 12., 19., 20., 30., float("nan")]},
                      index=pd.date_range("2020-01-01", periods=6, freq="30min"))
    result = degree_metric_table(df, metric="Degree-hours", aggregation="Daily",
                                 interval_minutes=30)
    assert result.iloc[:, 0].sum() == pytest.approx(5.)
    # KGT20/18.3 deliberately retains the negative contribution at 19 C.
    assert result.iloc[:, 1].sum() == pytest.approx(4.5)


@pytest.mark.parametrize("interval", [float("nan"), float("inf"), 0., -1.])
def test_invalid_degree_interval(interval):
    df = pd.DataFrame({"dry_bulb_temperature_c": [10.]},
                      index=pd.date_range("2020-01-01", periods=1, freq="h"))
    with pytest.raises(ValueError):
        degree_metric_table(df, metric="Degree-hours", interval_minutes=interval)


def test_night_threshold_eligible_population():
    df = pd.DataFrame({"dry_bulb_temperature_c": [21.] * 24},
                      index=pd.date_range("2020-01-01", periods=24, freq="h"))
    df.iloc[0, 0] = 20.
    df.iloc[1, 0] = float("nan")
    fig, note = temperature_threshold_figure(df, "Daily", mode="Tropical nights")
    assert sum(fig.data[0].y) == pytest.approx(9.)
    assert "10.0 valid eligible hours" in note
