"""R2.35B physical semantics and diagram admission; deterministic fixtures."""
import pandas as pd
import numpy as np
import pytest
from types import SimpleNamespace
from epw_climate_analyzer import measured_science as s

def source(id,frame):
    return SimpleNamespace(climate_id=id,data=frame,temporal=SimpleNamespace(native_interval_minutes=60))

def test_dwd_calendar_statistic_and_dimension_preservation():
    idx=pd.date_range("2024-01-01",periods=2,freq="MS",tz="UTC")
    frame=pd.DataFrame({"MO_TX":[5.,7.],"MX_TX":[10.,12.],"MO_FK":[3.,4.],
                       "MO_RR":[20.,30.],"MO_N":[4.,8.],"MO_SD_S":[1.,2.]},index=idx)
    from epw_climate_analyzer.dwd_calendar import MONTHLY
    frame.attrs.update(canonical_native_resolution="monthly",native_parameter_metadata={
        k:dict(unit=MONTHLY[k].unit,statistic=MONTHLY[k].statistic) for k in frame})
    fields,rejected=s.fields(source("dwd:fixture",frame))
    assert not rejected
    assert fields["MO_TX"].quantity=="mean_daily_temperature_max_c"
    assert fields["MX_TX"].quantity=="dry_bulb_temperature_max_c"
    assert fields["MO_FK"].unit=="Bft"
    assert fields["MO_RR"].quantity==s.TOTAL
    assert fields["MO_N"].values.tolist()==[5.,10.]
    assert fields["MO_SD_S"].values.tolist()==[3600.,7200.]
    assert "Precipitation and Snow" in s.pages(fields)
    assert "HVAC and Passive Design" not in s.pages(fields)
    for f in fields.values():
        with pytest.raises(ValueError):s.exact_hourly(f)
        with pytest.raises(ValueError):s.heatmap_matrix(f)

def test_actual_at_daily_metadata_dry_trace_and_midrange():
    idx=pd.date_range("2024-01-01",periods=3,freq="D",tz="UTC")
    frame=pd.DataFrame({"rr":[-1.,0.,4.],"tl_mittel":[0.,1.,2.],"cglo_j":[36.,72.,108.]},index=idx)
    frame.attrs.update(canonical_native_resolution="daily",geosphere_parameter_metadata={
        c:dict(unit=s.AT_CAL["daily",c][1],description=s.AT_CAL["daily",c][3]) for c in frame})
    fields,rejected=s.fields(source("geosphere:fixture",frame))
    assert not rejected
    assert fields["rr"].values.tolist()==[0.,0.,4.]
    assert frame.rr.tolist()==[-1.,0.,4.]
    assert fields["tl_mittel"].statistic=="midrange_extrema"
    np.testing.assert_allclose(fields["cglo_j"].values,[100.,200.,300.])
    frame.attrs["geosphere_parameter_metadata"]["rr"]["description"]="changed convention"
    fields,rejected=s.fields(source("geosphere:fixture",frame))
    assert "rr" in rejected and "rr" not in fields

def interval_field(q,stat="mean",minutes=10,offset=0):
    idx=pd.date_range("2024-06-01T00:10Z",periods=6,freq=f"{minutes}min")
    if minutes==60:idx=pd.date_range("2024-06-01T01:00Z",periods=6,freq="h")
    b=pd.DataFrame({"start":idx-pd.Timedelta(minutes=minutes)+pd.Timedelta(minutes=offset),
                    "end":idx+pd.Timedelta(minutes=offset),"hours":minutes/60},index=idx)
    return s.Field(q,q,s._unit(q),stat,"10min" if minutes==10 else "hourly","interval",
        pd.Series([1.,2.,3.,4.,5.,6.],index=idx),b)

def test_existing_hourly_kernel_conservation_and_missingness():
    t=interval_field("dry_bulb_temperature_c")
    g=interval_field("global_horizontal_radiation_wh_m2","sum")
    assert s.exact_hourly(t).tolist()==[3.5]
    assert s.exact_hourly(g).tolist()==[21.]
    assert s.exact_hourly(g).index[0]==pd.Timestamp("2024-06-01T00:00Z")
    t.values.iloc[2]=np.nan
    assert s.exact_hourly(t).isna().all()
    with pytest.raises(ValueError):s.exact_hourly(interval_field("dry_bulb_temperature_c","sample"))
    with pytest.raises(ValueError):s.exact_hourly(interval_field("dry_bulb_temperature_c",minutes=60,offset=40))

def test_dwd_approximate_solar_reference_no_hourly_promotion():
    idx=pd.date_range("2024-01-01",periods=2,freq="h",tz="UTC")
    q="global_horizontal_radiation_wh_m2"
    frame=pd.DataFrame({q:[1.,2.]},index=idx)
    frame.attrs.update(canonical_native_resolution="hourly",native_parameter_metadata={
        q:dict(long_name="solar:FG_LBERG",unit="Wh/m²",description="DWD ST")})
    fields,rejected=s.fields(source("dwd:fixture",frame))
    assert not rejected and fields[q].values.tolist()==[1.,2.]
    with pytest.raises(ValueError):s.heatmap_matrix(fields[q])
    with pytest.raises(ValueError):s.exact_hourly(fields[q])

def test_psychrometric_requires_coincident_physical_hourly_state():
    t=interval_field("dry_bulb_temperature_c",minutes=60)
    rh=interval_field("relative_humidity_pct",minutes=60)
    p=interval_field("atmospheric_station_pressure_pa",minutes=60)
    t.values[:]=20.;rh.values[:]=50.;p.values[:]=101325.
    result=s.psychrometric_mean_state({"t":t,"rh":rh,"p":p})
    assert len(result)==6
    np.testing.assert_allclose(result.humidity_ratio_g_kg.to_numpy(),7.26,rtol=.02)
    with pytest.raises(ValueError):s.psychrometric_mean_state({"t":t,"rh":rh})
    with pytest.raises(ValueError):s.psychrometric_mean_state({"t":t,"rh":rh,"p":interval_field("atmospheric_station_pressure_pa",minutes=60,offset=40)})
    with pytest.raises(ValueError):s.psychrometric_mean_state({"t":t,"t2":t,"rh":rh,"p":p})

def test_native_swiss_exact_source_and_statistic():
    from epw_climate_analyzer.meteoswiss_registry import reconcile_dictionary
    idx=pd.date_range("2024-06-01T01:00Z",periods=2,freq="h")
    f=pd.DataFrame({"tre200h0":[20.,21.],"ure200h0":[50.,60.]},index=idx)
    audit=reconcile_dictionary(pd.DataFrame([
        ("tre200h0","h","°C","Air temperature; hourly mean"),
        ("ure200h0","h","%","Relative humidity; hourly mean")],
        columns=["parameter","granularity","unit","description"]))
    f.attrs.update(r233c3_native_only=True,network="smn",series_kind="original",resolution="h",
        station_id="BER",source_parameter_audit=audit,inventory_windows={c:((idx[0],idx[-1]),) for c in f})
    fields,refused=s.fields(source("meteoswiss:fixture",f))
    assert not refused
    assert s.exact_hourly(fields["tre200h0"]).tolist()==[20.,21.]
    assert "Temperature" in s.pages(fields) and "Humidity and Psychrometrics" in s.pages(fields)
    assert "Natural Ventilation" not in s.pages(fields)
