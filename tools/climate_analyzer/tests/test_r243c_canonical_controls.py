"""One control layout, scientifically admitted choices, no debug output."""
import pandas as pd
import pytest
from epw_climate_analyzer.canonical_explorer_controls import (
    heatmap_options,heatmap_dimensions_for,native_period_label,qualification_receipts,choice)
from epw_climate_analyzer.measured_canonical import project,admission
from epw_climate_analyzer.measured_science import Field

def policy(res):
    idx=pd.to_datetime(["2020-01-01","2020-02-01","2021-01-01"],utc=True)
    f=Field("test","dry_bulb_temperature_c","°C","mean",res,"source reference",
            pd.Series([1.,2.,3.],index=idx))
    return admission(f,project(f))

@pytest.mark.parametrize("res,native,periods",[
    ("daily","Daily",("Day","Week","Month")),
    ("monthly","Monthly",("Month",)),
    ("annual","Annual",()),
])
def test_calendar_reference_no_finer_scale(res,native,periods):
    p=policy(res)
    assert native_period_label("Native",p)==native
    assert "Hourly" not in p.periods
    assert heatmap_options(p)[0]==periods
    assert "Hour of day" not in heatmap_options(p)[1]
    if periods:
        assert heatmap_dimensions_for(periods[0],p)==("Year",)
    else:
        assert "Heat map" not in p.charts

def test_epw_control_order_and_admission():
    assert heatmap_options()==(("Day","Week","Month"),("Hour of day","Year"))
    assert heatmap_dimensions_for("Day")==("Hour of day","Year")
    assert native_period_label("Native",None)=="Native"

def test_locked_choice_calls_same_widget(monkeypatch):
    from epw_climate_analyzer.i18n import widgets
    calls=[]
    def select(area,state,label,options,**kw):
        calls.append((label,options,kw))
        return options[0]
    monkeypatch.setattr(widgets,"localized_selectbox",select)
    choice(None,{},"Compare across",["Year"],key="test")
    choice(None,{},"Compare across",["Hour of day","Year"],key="test")
    assert calls[0][2]["disabled"] is True and calls[1][2]["disabled"] is False
    assert calls[0][2]["key"]==calls[1][2]["key"]
    with pytest.raises(ValueError):choice(None,{},"Compare across",[],key="test")

def test_diagnostics_are_not_production_widgets(monkeypatch):
    for k in ("IGE_R235HF1_BROWSER","IGE_R235_BROWSER_COUNTRY","IGE_R235A_BROWSER",
        "IGE_R235C_BROWSER","IGE_R233C3_BROWSER","IGE_R235Q_CLOUD_BROWSER",
        "IGE_R239_BROWSER","IGE_R237_FINAL_BROWSER","IGE_R243C_BROWSER"):
        monkeypatch.delenv(k,raising=False)
    assert not qualification_receipts()
    monkeypatch.setenv("IGE_R243C_BROWSER","1")
    assert qualification_receipts()
