"""R2.27: complete canonical statistics label coverage and display parity."""
import numpy as np
import pandas as pd
import pytest
from epw_climate_analyzer.statistics import calculated_statistics_tables,monthly_climate_summary,seasonal_climate_summary,extreme_day_summary,climate_statistics_interpretation
from epw_climate_analyzer.i18n.overview import label,note,table_display,csv_bytes,interpretation,quality,LABELS,INVARIANT,CHART_FAMILIES,local_value
from epw_climate_analyzer.i18n.translator import get_translator

def sample():
    idx=pd.date_range("2024-01-01",periods=24*366,freq="h")
    df=pd.DataFrame(index=idx)
    for col in ("dry_bulb_temperature_c","relative_humidity_pct","humidity_ratio_g_kg","moist_air_enthalpy_kj_kg","dew_point_temperature_c","wet_bulb_temperature_c","atmospheric_station_pressure_pa","global_horizontal_radiation_wh_m2","direct_normal_radiation_wh_m2","diffuse_horizontal_radiation_wh_m2","global_horizontal_illuminance_lux","wind_speed_m_s","wind_direction_deg","total_sky_cover_tenths","liquid_precipitation_depth_mm","snow_depth_cm","heating_degree_hours_kh","cooling_degree_hours_kh"):
        df[col]=10.+np.sin(np.arange(len(df))/100)
    df["hour_of_day"]=idx.hour;df["month_index"]=idx.month
    df["season"]=[("Winter","Spring","Summer","Autumn")[((m%12)//3)] for m in idx.month]
    return df

@pytest.mark.parametrize("locale",["en","de","es","ru"])
def test_overview(locale):
    df=sample()
    original=df.copy(deep=True)
    get_translator(locale)
    assert len(CHART_FAMILIES)==9
    for name,table in calculated_statistics_tables(df).items():
        assert name in LABELS
        for v in table.Metric:assert v in LABELS,v
        for v in table.Interpretation:assert v in LABELS or v.startswith("Timestamp: "),v
        for v in table.Unit:assert v in LABELS or v in INVARIANT,v
        result=table_display(table,locale,kind="metrics")
        assert result.shape==table.shape
        assert csv_bytes(result,locale)
        if locale!="en":
            assert result.columns[0]!=table.columns[0]
    for table in [monthly_climate_summary(df),seasonal_climate_summary(df),*[t.reset_index().rename(columns={"index":"Date"}) for t in extreme_day_summary(df).values()]]:
        for c in table:assert c in LABELS or c in INVARIANT,c
        result=table_display(table,locale,kind="summary")
        assert result.shape==table.shape
        np.testing.assert_equal(result.select_dtypes("number").to_numpy(),table.select_dtypes("number").to_numpy())
    assert interpretation(df,locale)
    if locale=="en":assert interpretation(df,locale)==climate_statistics_interpretation(df)
    else:assert interpretation(df,locale)!=climate_statistics_interpretation(df)
    assert quality(0,0,locale) and quality(3,1,locale)
    pd.testing.assert_frame_equal(df,original)

def test_formatted_values():
    assert local_value("8,760 (15.2%)","de")=="8.760 (15,2%)"
    assert local_value("1.2 / 3.4","ru")=="1,2 / 3,4"
    assert local_value("2024-01-02 03:00","ru")=="02.01.2024 в 03:00"


def test_calendar_summary_metric_identity_and_locale_roundtrip():
    from streamlit.testing.v1 import AppTest
    source = """
import pandas as pd
import streamlit as st
from epw_climate_analyzer.i18n import set_locale
from epw_climate_analyzer.i18n.overview import summary_metric_selector
s=st.session_state
locale=st.radio("Locale",["en","de","es","ru"],key="test_locale")
set_locale(s,locale)
for axis in ("Month","Season"):
    table=pd.DataFrame({axis:["Test"],"Hours":[100],"Mean dry-bulb [°C]":[12.5],"GHI [kWh/m²]":[50.]})
    s["resolved_"+axis]=summary_metric_selector(st,s,table,axis,locale)
"""
    at=AppTest.from_string(source).run(timeout=30)
    assert not list(at.exception)
    for axis in ("Month","Season"):
        assert at.session_state["r227_metric_"+axis]=="temperature"
        assert at.session_state["resolved_"+axis]=="Mean dry-bulb [°C]"
    at.selectbox(key="r227_metric_Month__i18n_en").select("ghi").run(timeout=30)
    for locale in ("de","es","ru","en"):
        at.radio(key="test_locale").set_value(locale).run(timeout=30)
        assert not list(at.exception)
        assert at.session_state["r227_metric_Month"]=="ghi"
        assert at.session_state["resolved_Month"]=="GHI [kWh/m²]"
        assert at.session_state["r227_metric_Season"]=="temperature"
        assert at.selectbox(key="r227_metric_Month__i18n_"+locale).value=="ghi"
    for table,axis in ((monthly_climate_summary(sample()),"Month"),(seasonal_climate_summary(sample()),"Season")):
        from epw_climate_analyzer.i18n.overview import summary_metric_choices
        assert len(summary_metric_choices(table,axis))==len(table.columns)-1
