"""R2.42C: DWD source-specific hourly fields and shared chart admission."""
from datetime import date
import numpy as np
import pandas as pd
import pytest
from epw_climate_analyzer import dwd,measured_science as science
from epw_climate_analyzer.dwd_hourly_registry import F,BY_QUANTITY,CATEGORICAL
from epw_climate_analyzer.dwd_provider import DWDProviderAdapter,COLLECTIONS
from epw_climate_analyzer.dwd_universal_ui import load_dataset
from epw_climate_analyzer.provider_contract import StationKey
from epw_climate_analyzer.measured_canonical import project,admission,categorical_figure,normalized_export
from epw_climate_analyzer.measured_variable_table import dwd_rows,name
from epw_climate_analyzer.measured_parameter_order import ordered
from epw_climate_analyzer.observation_coverage import ATTR
from test_r234d_provider import fixture,zipped

KEY=COLLECTIONS[1]
DAY=date(2024,1,1)
def archive(product):
    if product=="solar":
        from epw_climate_analyzer.dwd import Archive
        return Archive(product,"00044",pd.Timestamp("2020-01-01",tz="UTC"),pd.Timestamp("2025-12-31",tz="UTC"),"fixture://solar",60)
    p=dwd.HOURLY_PRODUCTS[product][0]
    return dwd.parse_archive_index(product,f'<a href="stundenwerte_{p}_00044_20200101_20251231_hist.zip">zip</a>',60)[0]
def sample(product):
    cols=list(dwd.HOURLY_PRODUCTS[product][2])
    def value(c,i):
        if i==2:return "-999"
        spec=F.get((product,c))
        if spec and spec.statistic=="category":return ("P","I")[i] if c.endswith("_I") else ("0","3")[i] if c not in ("WW_TEXT",) and not c.endswith("CSA") else ("Cu","Ns")[i]
        if spec and spec.native_unit=="hPa":return ("1000","1001")[i]
        if spec and spec.native_unit=="1/8":return ("0","8")[i]
        return ("1","2")[i]
    stamps=("2024010100:00","2024010101:00","2024010102:00") if product=="solar" else ("2024010100","2024010101","2024010102")
    rows=[["44",stamp,"10",*[value(c,i) for c in cols],"eor"] for i,stamp in enumerate(stamps)]
    return zipped(";".join(["STATIONS_ID","MESS_DATUM","QN_8",*cols,"eor"])+"\n"+"\n".join(";".join(r) for r in rows)+"\n")

def test_full_product_registry_unique():
    assert len(dwd.HOURLY_PRODUCTS)==15
    cols=[q for _,_,m in dwd.HOURLY_PRODUCTS.values() for q,_ in m.values()]
    assert len(cols)==len(set(cols))==57
    assert len(F)==42 and len(CATEGORICAL)==15
    assert "MESS_DATUM_WOZ" not in dwd.HOURLY_PRODUCTS["solar"][2]

@pytest.mark.parametrize("product",sorted({p for p,c in F}))
def test_all_new_fields_native_load_and_chart(product):
    rows,_=fixture(KEY);a=archive(product)
    adapter=DWDProviderAdapter(catalogue_loader=lambda _:(rows,(a,)),fixed_get=lambda _:sample(product))
    variables={v.native_id:v for v in adapter.variables(StationKey(KEY,"00044"))}
    selected=tuple(product+":"+c for p,c in F if p==product)
    ds=load_dataset(adapter,KEY,"00044",selected,DAY,DAY)
    fs,refused=science.fields(ds)
    assert not refused and len(fs)==len(selected)
    assert ds.data.attrs[ATTR]["loaded"]==len(selected)
    assert not any(c.startswith("quality_flag__") for c in ds.data)
    for f in fs.values():
        spec=BY_QUANTITY[f.quantity]
        assert f.unit==spec.unit and f.statistic==spec.statistic
        assert pd.isna(f.values.iloc[-1])
        x=project(f);policy=admission(f,x)
        if f.statistic=="category":
            assert policy.charts==("Category time series","Category frequency")
            assert not policy.heatmap_dimensions()
            fig=categorical_figure(x,f,"Category frequency",("Code","Count"))
            assert sum(fig.data[0].y)==2 and fig.layout.xaxis.type=="category"
            assert len(categorical_figure(x,f,"Category time series",("Code","Count")).data[0].x)==2
            cov=next(v for v in ds.data.attrs[ATTR]["fields"] if v["column"]==f.quantity)
            assert cov["numeric"]==0 and cov["native_text"]==2
        elif f.statistic=="direction":
            assert policy.charts==("Time series / Profile",)
        else:
            assert {"Time series / Profile","Histogram","Duration curve","Heat map","Monthly boxplot","Monthly violin plot"}<=set(policy.charts)
            assert "Year" in policy.heatmap_dimensions()
            assert ("Hour of day" in policy.heatmap_dimensions())==(product!="solar")
        assert len(normalized_export(x,f))>0
        with pytest.raises(ValueError):science.exact_hourly(f)
    if product=="pressure":assert ds.data.sea_level_pressure_dwd_pa.iloc[0]==100000.
    if product=="cloud_type":
        assert ds.data.dwd_cloud_type_total_sky_cover_tenths.iloc[:2].tolist()==[0.,10.]
        assert ds.data.dwd_cloud_type_cloud_observation_method.iloc[:2].tolist()==["P","I"]
    if product=="moisture":assert "atmospheric_station_pressure_pa" not in ds.data
    if product=="wind_synop":assert "wind_speed_m_s" not in ds.data
    if product=="precipitation":assert "total_precipitation_depth_mm" not in ds.data
    for r in dwd_rows(KEY,variables):
        assert name(r,"ru") and name(r,"en")

def test_duplicate_product_fields_stay_independent():
    rows,_=fixture(KEY);a,b=archive("dew_point"),archive("moisture")
    adapter=DWDProviderAdapter(catalogue_loader=lambda _:(rows,(a,b)),
        fixed_get=lambda u:sample("dew_point" if u==a.url else "moisture"))
    selected=("dew_point:TT","moisture:TT_STD","dew_point:TD","moisture:TD_STD")
    ds=load_dataset(adapter,KEY,"00044",selected,DAY,DAY)
    assert len(science.fields(ds)[0])==4
    assert "dry_bulb_temperature_c" not in ds.data
    assert "dew_point_temperature_dwd_tf_c" in ds.data

def test_ground_depth_sort():
    rows,_=fixture(KEY);a=archive("soil_temperature")
    adapter=DWDProviderAdapter(catalogue_loader=lambda _:(rows,(a,)))
    vars={v.native_id:v for v in adapter.variables(StationKey(KEY,"00044"))}
    assert [r.code.split(":")[1] for r in ordered(dwd_rows(KEY,vars))]==["V_TE002","V_TE005","V_TE010","V_TE020","V_TE050","V_TE100"]

def test_cloud_unknown_not_physical_and_raw_unchanged():
    from epw_climate_analyzer.dwd_hourly_registry import project_values
    raw=pd.Series([-1.,0.,10.,11.25,np.nan])
    v=project_values("dwd_cloudiness_total_sky_cover_tenths",raw)
    assert v.isna().tolist()==[True,False,False,True,True]
    assert raw.iloc[0]==-1

def test_mixed_precipitation_does_not_duplicate_indicator_columns():
    rows,_=fixture(KEY);a=archive("precipitation")
    adapter=DWDProviderAdapter(catalogue_loader=lambda _:(rows,(a,)),fixed_get=lambda _:sample("precipitation"))
    selected=("precipitation:R1","precipitation:RS_IND","precipitation:WRTR")
    ds=load_dataset(adapter,KEY,"00044",selected,DAY,DAY,quality_flags=("precipitation",))
    assert ds.data.columns.is_unique
    assert len(science.fields(ds)[0])==3
