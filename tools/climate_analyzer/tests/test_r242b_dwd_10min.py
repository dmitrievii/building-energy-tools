"""R2.42B documented DWD ten-minute fields, historical identity and charts."""
from dataclasses import replace
from datetime import date
import numpy as np
import pandas as pd
import pytest
from epw_climate_analyzer import dwd
from epw_climate_analyzer.dwd_10min_registry import FIELDS,EXCLUDED
from epw_climate_analyzer.dwd_provider import DWDProviderAdapter,COLLECTIONS
from epw_climate_analyzer.dwd_universal_ui import load_dataset
from epw_climate_analyzer.provider_contract import StationKey
from epw_climate_analyzer.measured_parameter_order import dwd_availability
from epw_climate_analyzer.measured_variable_table import dwd_rows
from epw_climate_analyzer.measured_science import fields
from epw_climate_analyzer.measured_canonical import project,admission,normalized_export
from epw_climate_analyzer.observation_coverage import ATTR
from test_r234d_provider import fixture,zipped

KEY=COLLECTIONS[0]
DAY=date(2024,1,1)
def archive(product,station="00044",a="20200101",b="20251231"):
    code=dwd.PRODUCTS[product][0]
    return dwd.parse_archive_index(product,
        f'<a href="10minutenwerte_{code}_{station}_{a}_{b}_hist.zip">archive</a>',10)[0]

def sample(product,fields=None):
    cols=list(dwd.PRODUCTS[product][2]) if fields is None else list(fields)
    rows=[["44","202401010000","1"]+["0" if c=="RWS_IND_10" else "359" if c=="DX_10" else "-4" if c in ("TN_10","TN5_10","TM5_10","TD_10") else "8" for c in cols],
          ["44","202401010010","1"]+["3" if c=="RWS_IND_10" else "1" if c=="DX_10" else "10" for c in cols],
          ["44","202401010020","1"]+["-999" for _ in cols]]
    return zipped(";".join(["STATIONS_ID","MESS_DATUM","QN",*cols,"eor"])+"\n"+"\n".join(";".join([*r,"eor"]) for r in rows)+"\n")

def test_source_scope_and_non_duplicate_quantities():
    assert len(dwd.PRODUCTS)==6
    cols=[q for _,_,m in dwd.PRODUCTS.values() for q,_ in m.values()]
    assert len(cols)==len(set(cols))==22
    assert "wind_test" not in dwd.PRODUCTS and "wind_test" in EXCLUDED
    assert not set(FIELDS).intersection({c for _,_,m in dwd.HOURLY_PRODUCTS.values() for c in m})

@pytest.mark.parametrize("product",["air_temperature","extreme_temperature","extreme_wind","precipitation"])
def test_full_native_source_and_chart_binding(product):
    rows,_=fixture(KEY)
    file=archive(product)
    adapter=DWDProviderAdapter(catalogue_loader=lambda _:(rows,(file,)),fixed_get=lambda _:sample(product))
    variables=adapter.variables(StationKey(KEY,"00044"))
    selected=tuple(v.native_id for v in variables if v.native_id.split(":")[1] in FIELDS)
    ds=load_dataset(adapter,KEY,"00044",selected,DAY,DAY)
    fs,refused=fields(ds)
    assert not refused
    assert ds.data.attrs[ATTR]["loaded"]==len(selected)
    assert len(fs)==len(selected)
    assert not any(c.startswith("quality_flag__") for c in ds.data)
    for f in fs.values():
        native=f.code.split(":")[1];spec=FIELDS[native]
        assert f.quantity==spec.quantity and f.statistic==spec.statistic
        assert f.values.isna().iloc[-1]
        p=admission(f,project(f))
        if f.statistic=="category":
            assert p.charts==("Category time series","Category frequency")
            assert f.values.iloc[:2].tolist()==["0","3"]
            assert not p.heatmap_dimensions()
        elif f.statistic=="paired_max_direction":
            assert p.charts==("Time series / Profile",)
            assert not p.heatmap_dimensions()
        else:
            assert {"Time series / Profile","Histogram","Duration curve","Heat map","Monthly boxplot","Monthly violin plot"}<=set(p.charts)
            assert p.heatmap_dimensions()==("Year",)
        assert len(normalized_export(project(f),f))>0
    if product=="air_temperature":
        assert "dew_point_temperature_c" not in ds.data
        assert ds.data.dwd_calculated_dew_point_temperature_c.iloc[0]==-4.
    if product=="precipitation":
        assert ds.data.dwd_precipitation_indicator.iloc[:2].tolist()==[0.,3.]
    if product=="extreme_wind":
        assert ds.data.wind_gust_direction_deg.iloc[:2].tolist()==[359.,1.]
        assert "wind_speed_m_s" not in ds.data

def test_outside_and_partial_missingness_are_independent():
    rows,_=fixture(KEY)
    t=archive("extreme_temperature")
    old=archive("extreme_wind",a="20000101",b="20001231")
    foreign=archive("extreme_wind",station="00045")
    adapter=DWDProviderAdapter(catalogue_loader=lambda _:(rows,(t,old,foreign)),fixed_get=lambda url:sample("extreme_temperature"))
    sk=StationKey(KEY,"00044")
    variables={v.native_id:v for v in adapter.variables(sk)}
    table=dwd_rows(KEY,variables)
    availability=dwd_availability(adapter,sk,table,DAY,DAY)
    assert availability["extreme_wind:FX_10"].status=="outside"
    ds=load_dataset(adapter,KEY,"00044",("extreme_temperature:TX_10","extreme_wind:FX_10"),DAY,DAY,
                    quality_flags=("extreme_temperature",))
    assert ds.data.wind_gust_speed_m_s.isna().all()
    assert ds.data.attrs[ATTR]["fields"][1]["status"]=="not_returned"
    assert "quality_flag__dwd_extreme_temperature_QN" in ds.data
    with pytest.raises(ValueError,match="DWD field missing"):
        dwd.parse_product_zip(t,sample("extreme_temperature",("TX_10",)),("dry_bulb_temperature_min_c",),
                              pd.Timestamp("2024-01-01",tz="UTC"),pd.Timestamp("2024-01-02",tz="UTC"))

def test_pre_2000_fixed_mez_not_dst():
    a=archive("extreme_temperature",a="19990101",b="19991231")
    payload=zipped("STATIONS_ID;MESS_DATUM;QN;TX_10;eor\n44;199907010010;1;20;eor\n")
    f=dwd.parse_product_zip(a,payload,("dry_bulb_temperature_max_c",),
                            pd.Timestamp("1999-06-30",tz="UTC"),pd.Timestamp("1999-07-02",tz="UTC"))
    assert f.index[0]==pd.Timestamp("1999-06-30T23:10Z")
