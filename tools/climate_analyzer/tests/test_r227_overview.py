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
