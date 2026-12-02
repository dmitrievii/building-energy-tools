"""Canonical Overview baseline comparison: all statistics tables, both calendar summaries and all extremes."""
import json,sys
from pathlib import Path
import numpy as np
import pandas as pd
from epw_climate_analyzer.statistics import calculated_statistics_tables,monthly_climate_summary,seasonal_climate_summary,extreme_day_summary,climate_statistics_interpretation

def sample():
    idx=pd.date_range("2024-01-01",periods=24*366,freq="h")
    df=pd.DataFrame(index=idx)
    for col in ("dry_bulb_temperature_c","relative_humidity_pct","humidity_ratio_g_kg","moist_air_enthalpy_kj_kg","dew_point_temperature_c","wet_bulb_temperature_c","atmospheric_station_pressure_pa","global_horizontal_radiation_wh_m2","direct_normal_radiation_wh_m2","diffuse_horizontal_radiation_wh_m2","global_horizontal_illuminance_lux","wind_speed_m_s","wind_direction_deg","total_sky_cover_tenths","liquid_precipitation_depth_mm","snow_depth_cm","heating_degree_hours_kh","cooling_degree_hours_kh"):
        df[col]=10.+np.sin(np.arange(len(df))/100)
    df["hour_of_day"]=idx.hour;df["month_index"]=idx.month
    df["season"]=[("Winter","Spring","Summer","Autumn")[((m%12)//3)] for m in idx.month]
    return df


def snap(df):
    return {"tables":{k:v.to_json(orient="split",date_format="iso",double_precision=15) for k,v in calculated_statistics_tables(df).items()},
      "monthly":monthly_climate_summary(df).to_json(orient="split",double_precision=15),
      "seasonal":seasonal_climate_summary(df).to_json(orient="split",double_precision=15),
      "extreme":{k:v.to_json(orient="split",double_precision=15) for k,v in extreme_day_summary(df).items()},
      "interpretation":climate_statistics_interpretation(df)}

if __name__=="__main__":
    df=sample()
    missing=df.copy();missing.loc[missing.index[::37],"dry_bulb_temperature_c"]=np.nan
    result={"leap":snap(df),"filtered":snap(df.iloc[1000:3500]),"missing":snap(missing),"non_leap":snap(df.loc[~((df.index.month==2)&(df.index.day==29))])}
    Path(sys.argv[1]).write_text(json.dumps(result,sort_keys=True,ensure_ascii=False,indent=2))
